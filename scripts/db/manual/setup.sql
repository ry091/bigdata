DROP DATABASE IF EXISTS traffic_risk_db;
CREATE DATABASE traffic_risk_db;

\c traffic_risk_db

CREATE EXTENSION IF NOT EXISTS postgis;
-- pgRouting para algoritmos de grafos
CREATE EXTENSION IF NOT EXISTS pgrouting;
-- hstore para manejo de atributos adicionales de OSM
CREATE EXTENSION IF NOT EXISTS hstore;


SELECT PostGIS_Full_Version();
SELECT pgr_version();

