#!/bin/bash
# 1. Verificar VENV
if [ ! -d ".venv" ]; then
    echo "❌ Error: No se encontró el entorno virtual .venv"
    echo "Ejecuta: python3 -m venv .venv && pip install -r requirements.txt"
    exit 1
fi
source .venv/bin/activate

# 2. Iniciar Servicios
python scripts/ingestion/producer_active.py > /dev/null 2>&1 &
PID_PROD=$!
python scripts/processing/risk_monitor.py > /dev/null 2>&1 &
PID_MON=$!
pkill -f uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 > /dev/null 2>&1 &
PID_API=$!
echo "✅ Servicios Iniciados."
echo "   - Producer: $PID_PROD | Monitor: $PID_MON | API: $PID_API"
echo "Dashboard: http://localhost:8000"
