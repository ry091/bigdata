
### 1. Levantar
Inicia la base de datos y Kafka:
```bash
docker compose up -d
```
*Espera unos 30 segundos para que Postgres y Kafka inicien completamente.*


### 2. Entorno Python
Crea tu entorno virtual e instala dependencias:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Iniciar Servicios

```bash
./start_all.sh
```

Abre tu navegador en: **http://localhost:8000**

## 🛠️ Herramientas de Mantenimiento

*   **Entrenar Modelo ML**: `python scripts/ml/train_accident_prediction.py`
*   **Recalcular Riesgo Histórico**: (SQL) Ejecutar `scripts/db/calc_historical_risk.sql` 


