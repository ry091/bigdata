DROP TABLE IF EXISTS live_traffic CASCADE;

CREATE TABLE live_traffic (
    edge_id BIGINT PRIMARY KEY,
    congestion_level VARCHAR(10), -- 'rojo', 'negro', 'verde'
    bus_count INT,
    avg_speed FLOAT,
    risk_score FLOAT,
    last_update TIMESTAMP DEFAULT NOW()
);

-- Indice para limpieza y consultas rapidas
CREATE INDEX idx_live_traffic_update ON live_traffic(last_update);

-- Funcion para actualizar timestamp automaticamente
CREATE OR REPLACE FUNCTION update_last_update_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_update = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_live_traffic_modtime
    BEFORE UPDATE ON live_traffic
    FOR EACH ROW
    EXECUTE FUNCTION update_last_update_column();

-- Vista opcional para debugger geoespacial (Join con Ways)
CREATE OR REPLACE VIEW view_traffic_map AS
SELECT 
    w.gid, 
    w.the_geom, 
    lt.congestion_level,
    lt.avg_speed
FROM ways w
JOIN live_traffic lt ON w.gid = lt.edge_id;
