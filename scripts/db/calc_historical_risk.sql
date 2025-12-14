-- 1. Crear tabla de resumen de accidentes por nombre
DROP TABLE IF EXISTS street_accident_summary;
CREATE TABLE street_accident_summary AS
SELECT 
    UPPER(UNACCENT(street_1)) as clean_name,
    COUNT(*) as accident_count
FROM historial_accidentes
WHERE street_1 IS NOT NULL
GROUP BY 1;

-- Indice para match rapido
CREATE INDEX idx_acc_summary_name ON street_accident_summary(clean_name);

-- 2. Agregar columna de riesgo a 'ways' (si no existe)
ALTER TABLE ways ADD COLUMN IF NOT EXISTS historical_risk_factor float DEFAULT 1.0;

-- 3. Actualizar scores en ways
-- Logica:
-- > 100 accidentes: Factor 2.0 (Muy Peligroso)
-- > 50 accidentes: Factor 1.5
-- > 10 accidentes: Factor 1.2
-- Default: 1.0
WITH risk_map AS (
    SELECT clean_name,
           CASE 
               WHEN accident_count > 500 THEN 3.0
               WHEN accident_count > 100 THEN 2.0
               WHEN accident_count > 20 THEN 1.5
               ELSE 1.1
           END as factor
    FROM street_accident_summary
)
UPDATE ways w
SET historical_risk_factor = rm.factor
FROM risk_map rm
WHERE UPPER(UNACCENT(w.name)) = rm.clean_name;

-- Verificacion
SELECT name, historical_risk_factor FROM ways ORDER BY historical_risk_factor DESC LIMIT 10;
