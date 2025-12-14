-- Restauracion de emergencia de tabla semaforos
-- Al no tener la fuente original, creamos la estructura para que el sistema funcione.

CREATE TABLE IF NOT EXISTS semaforos (
    gid SERIAL PRIMARY KEY,
    the_geom geometry(Point, 4326)
);

CREATE INDEX IF NOT EXISTS idx_semaforos_geom ON semaforos USING GIST(the_geom);

-- Opcional: Insertar un semaforo dummy en el centro para pruebas
INSERT INTO semaforos (the_geom) VALUES (ST_SetSRID(ST_Point(-70.6693, -33.4489), 4326));
