\set start_node 13003
\set end_node 15001

SELECT 'Ruta Estandar (Distancia)' as tipo, count(*) as segmentos, sum(cost) as costo_total_metros
FROM pgr_dijkstra(
    'SELECT gid as id, source, target, length_m as cost, length_m as reverse_cost FROM ways',
    :start_node::bigint, 
    :end_node::bigint, 
    false
);

-- Costo = length_m * Multiplicador de Riesgo
-- Verde: x1, Amarillo: x1.5, Rojo: x3, Negro: x10  
SELECT 'Ruta Smart (Evita Trafico)' as tipo, count(*) as segmentos, sum(cost) as costo_smart
FROM pgr_dijkstra(
    $$
    SELECT w.gid as id, 
           w.source, 
           w.target, 
           w.length_m * 
           CASE 
               WHEN lt.congestion_level = 'negro' THEN 10.0 
               WHEN lt.congestion_level = 'rojo' THEN 3.0 
               WHEN lt.congestion_level = 'amarillo' THEN 1.5 
               ELSE 1.0 
           END as cost, 
           w.length_m * 
           CASE 
               WHEN lt.congestion_level = 'negro' THEN 10.0 
               WHEN lt.congestion_level = 'rojo' THEN 3.0 
               WHEN lt.congestion_level = 'amarillo' THEN 1.5 
               ELSE 1.0 
           END as reverse_cost
    FROM ways w
    LEFT JOIN live_traffic lt ON w.gid = lt.edge_id
    $$,
    :start_node::bigint, 
    :end_node::bigint, 
    false
);

-- Detalle de la Ruta Smart (Para visualizar calles)
SELECT 
    b.name as calle,
    lt.congestion_level as estado_trafico,
    round(b.length_m::numeric, 0) as metros
FROM pgr_dijkstra(
    $$
    SELECT w.gid as id, 
           w.source, 
           w.target, 
           w.length_m * 
           CASE 
               WHEN lt.congestion_level = 'negro' THEN 10.0 
               WHEN lt.congestion_level = 'rojo' THEN 3.0 
               WHEN lt.congestion_level = 'amarillo' THEN 1.5 
               ELSE 1.0 
           END as cost, 
           w.length_m * 
           CASE 
               WHEN lt.congestion_level = 'negro' THEN 10.0 
               WHEN lt.congestion_level = 'rojo' THEN 3.0 
               WHEN lt.congestion_level = 'amarillo' THEN 1.5 
               ELSE 1.0 
           END as reverse_cost
    FROM ways w
    LEFT JOIN live_traffic lt ON w.gid = lt.edge_id
    $$,
    :start_node::bigint, 
    :end_node::bigint, 
    false
) a
JOIN ways b ON a.edge = b.gid
LEFT JOIN live_traffic lt ON b.gid = lt.edge_id
LIMIT 20;
