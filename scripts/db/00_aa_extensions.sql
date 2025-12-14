-- Asegurar que PostGIS y pgRouting existen ANTES de cargar datos
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;
CREATE EXTENSION IF NOT EXISTS unaccent;
