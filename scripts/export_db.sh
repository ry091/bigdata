#!/bin/bash


OUTPUT_FILE="scripts/db/00_init_dump.sql.gz"

# Tablas a exportar (Estructurales + Históricas + Configuración Grafo)
TABLES="-t ways -t ways_vertices_pgr -t semaforos -t historial_accidentes -t historial_clima -t holidays -t spatial_ref_sys -t configuration -t osm_nodes -t osm_ways -t osm_relations"

PGPASSWORD=password pg_dump -h localhost -p 5433 -U postgres -d traffic_risk_db \
    $TABLES \
    -F p -c --if-exists -O \
    | sed '/^\\restrict/d' \
    | sed '/^\\unrestrict/d' \
    | gzip -9 > $OUTPUT_FILE

ls -lh $OUTPUT_FILE


