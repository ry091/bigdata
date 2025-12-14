from fastapi import FastAPI, Request, Query
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text
import json
import joblib
import pandas as pd
from datetime import datetime
import holidays
import math

app = FastAPI()

# db
DB_URL = "postgresql://postgres:password@localhost:5433/traffic_risk_db"
engine = create_engine(DB_URL)

# ml
try:
    risk_model = joblib.load('risk_model.pkl')
    print("Modelo ML cargado correctamente.")
except:
    print("Advertencia: No se encontró risk_model.pkl. Usando dummy.")
    risk_model = None

# templates y estaticos
templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/geocode")
def geocode_address(q: str):
    """Busca calles en la DB y retorna coordenadas del centroide"""
    if not q or len(q) < 3: return []
    
    query = """
    SELECT json_build_object(
        'name', name,
        'lat', st_y(st_centroid(the_geom)),
        'lon', st_x(st_centroid(the_geom))
    )
    FROM ways 
    WHERE UNACCENT(name) ILIKE UNACCENT(:q)
    ORDER BY length_m DESC -- Priorizar tramos largos (Avenidas principales)
    LIMIT 5;
    """
    with engine.connect() as conn:
        results = conn.execute(text(query), {"q": f"%{q}%"}).scalars().all()
    return results

def get_ml_multiplier(target_date: datetime):
    if not risk_model: return 1.0
    

    row = pd.DataFrame([{
        'mes': target_date.month,
        'dia_semana': target_date.weekday(),
        'hora_num': target_date.hour,
        'es_finde': 1 if target_date.weekday() >= 5 else 0,
        'es_feriado': 1 if target_date in holidays.CL() else 0,
        'temperature_2m_max': 25.0, # Default calor
        'rain_sum': 0.0,
        'lluvia_fuerte': 0 
    }])
    
    # Predecir Probabilidad de Riesgo (Clase 1 = Grave)
    try:
        prob = risk_model.predict_proba(row)[0][1] # Probabilidad de accidente grave
        # Convertir probabilidad (0.0 - 1.0) a Multiplicador (1.0 - 5.0)
        # Si prob > 0.5 (Alta), penalizar 
        multiplier = 1.0 + (prob * 4.0) 
        return float(multiplier)
    except:
        return 1.0

from datetime import timedelta

SANTIAGO_BBOX = {
    "min_lat": -33.9, "max_lat": -33.0,
    "min_lon": -71.2, "max_lon": -70.0
}

def is_in_santiago(lat, lon):
    return (SANTIAGO_BBOX["min_lat"] <= lat <= SANTIAGO_BBOX["max_lat"]) and \
           (SANTIAGO_BBOX["min_lon"] <= lon <= SANTIAGO_BBOX["max_lon"])

@app.get("/api/historical-risk")
def get_historical_risk_segments(
    min_lon: float = Query(None), min_lat: float = Query(None), 
    max_lon: float = Query(None), max_lat: float = Query(None)
):
    """Retorna segmentos peligrosos dentro del BBOX visible (Viewport Loading)."""
    
    if min_lon is None:
        return JSONResponse(content={"type": "FeatureCollection", "features": []})

    query = """
    SELECT json_build_object(
        'type', 'FeatureCollection',
        'features', json_agg(
            json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(the_geom)::json,
                'properties', json_build_object(
                    'name', name,
                    'risk_factor', historical_risk_factor
                )
            )
        )
    )
    FROM ways 
    WHERE historical_risk_factor > 1.2
    AND ST_Intersects(the_geom, ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326));
    """
    
    with engine.connect() as conn:
        result = conn.execute(text(query), {
            "min_lon": min_lon, "min_lat": min_lat,
            "max_lon": max_lon, "max_lat": max_lat
        }).scalar()
        
    # Manejar caso de resultado nulo (ningun punto en la vista)
    if result is None: 
        result = {"type": "FeatureCollection", "features": []}
        
    return JSONResponse(content=result)

@app.get("/api/route")
def calculate_route(start_lat: float, start_lon: float, end_lat: float, end_lon: float, time_iso: str = None):
    """Calcula ruta. Si time_iso viene, usa Prediccion + Historico. Chequea BBOX."""
    
    # 1. Validar Region Metropolitana
    if not (is_in_santiago(start_lat, start_lon) and is_in_santiago(end_lat, end_lon)):
        return JSONResponse(content={"error": "Coordenadas fuera de la Región Metropolitana de Santiago"}, status_code=400)
    
    # ... Logica de tiempos ...
    target_dt = datetime.now()
    if time_iso:
        try:
            target_dt = datetime.fromisoformat(time_iso)
        except: pass
        
    ml_factor = get_ml_multiplier(target_dt)
    
    suggestions = []
    if ml_factor > 1.2:
        for i in range(1, 4):
            future_dt = target_dt + timedelta(hours=i)
            future_factor = get_ml_multiplier(future_dt)
            if future_factor < ml_factor:
                suggestions.append({
                    "time": future_dt.strftime("%H:%M"),
                    "factor": round(future_factor, 2),
                    "improvement": f"{int((1 - future_factor/ml_factor)*100)}% menos riesgo"
                })
        suggestions.sort(key=lambda x: x['factor'])


    # Costo = (Longitud * RiesgoHistorico * FactorML) + (Penalizacion Semaforo)
    # Penalizacion Semaforo: +150 metros (aprox 20-30 segs de espera)
    
    cost_sql = f"""
        (w.length_m * w.historical_risk_factor * {ml_factor}) + 
        (CASE WHEN w.has_traffic_light THEN 150.0 ELSE 0.0 END)
    """
    route_mode = f"Predictivo (ML: {ml_factor:.2f}x + Semaforos)"

    query_nodes = """
    SELECT id FROM ways_vertices_pgr 
    ORDER BY the_geom <-> ST_SetSRID(ST_Point(:lon, :lat), 4326) 
    LIMIT 1;
    """
    
    with engine.connect() as conn:
        source = conn.execute(text(query_nodes), {"lon": start_lon, "lat": start_lat}).scalar()
        target = conn.execute(text(query_nodes), {"lon": end_lon, "lat": end_lat}).scalar()
    
    query_route = f"""
    SELECT json_build_object(
        'type', 'FeatureCollection',
        'properties', json_build_object(
            'mode', '{route_mode}', 
            'ml_factor', {ml_factor},
            'suggestions', '{json.dumps(suggestions)}'::json
        ),
        'features', json_agg(
            json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(b.the_geom)::json,
                'properties', json_build_object(
                    'name', b.name,
                    'hist_risk', b.historical_risk_factor,
                    'traffic_light', b.has_traffic_light
                )
            )
        )
    )
    FROM pgr_dijkstra(
        $$
        SELECT w.gid as id, 
               w.source, 
               w.target, 
               {cost_sql} as cost, 
               {cost_sql} as reverse_cost
        FROM ways w
        $$,
        :source, 
        :target, 
        false
    ) a
    JOIN ways b ON a.edge = b.gid;
    """
    
    try:
        with engine.connect() as conn:
            geojson = conn.execute(text(query_route), {"source": source, "target": target}).scalar()
        return JSONResponse(content=geojson)
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.get("/api/risk-segments")
def get_risk_segments():
    """Retorna segmentos con riesgo alto (Rojo/Negro) como GeoJSON"""
    query = """
    SELECT json_build_object(
        'type', 'FeatureCollection',
        'features', json_agg(
            json_build_object(
                'type', 'Feature',
                'geometry', ST_AsGeoJSON(w.the_geom)::json,
                'properties', json_build_object(
                    'id', w.gid,
                    'name', w.name,
                    'congestion', lt.congestion_level,
                    'speed', lt.avg_speed
                )
            )
        )
    )
    FROM ways w
    JOIN live_traffic lt ON w.gid = lt.edge_id
    WHERE lt.congestion_level IN ('rojo', 'negro')
    LIMIT 10000;
    """
    with engine.connect() as conn:
        result = conn.execute(text(query)).scalar()
    return JSONResponse(content=result)

