DROP TABLE IF EXISTS live_traffic;

CREATE TABLE live_traffic (
    edge_id bigint PRIMARY KEY,
    congestion_level text, -- 'verde', 'amarillo', 'rojo', 'negro'
    avg_speed float,
    bus_count int,
    risk_score float,
    last_update timestamp DEFAULT NOW()
);

CREATE INDEX idx_live_traffic_update ON live_traffic(last_update);

CREATE OR REPLACE VIEW view_traffic_map AS
SELECT 
    w.gid, 
    w.the_geom, 
    COALESCE(lt.congestion_level, 'gris') as color,
    lt.avg_speed,
    lt.risk_score
FROM ways w
LEFT JOIN live_traffic lt ON w.gid = lt.edge_id;
