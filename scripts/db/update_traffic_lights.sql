-- 1. Agregar columna flag a 'ways'
ALTER TABLE ways ADD COLUMN IF NOT EXISTS has_traffic_light BOOLEAN DEFAULT FALSE;

-- 2. Asegurar indices espaciales para velocidad
CREATE INDEX IF NOT EXISTS idx_semaforos_geom ON semaforos USING GIST(geom);
CREATE INDEX IF NOT EXISTS idx_ways_geom ON ways USING GIST(the_geom);

-- 3. Marcar segmentos cercanos a semaforos (Radio 15 metros)
UPDATE ways w
SET has_traffic_light = TRUE
FROM semaforos s
WHERE ST_DWithin(w.the_geom, s.geom, 0.00015); -- Aprox 15m en grados (si SRID 4326)

-- Verificacion
SELECT count(*) as num_segments_with_lights FROM ways WHERE has_traffic_light = TRUE;
