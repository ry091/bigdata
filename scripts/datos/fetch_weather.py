import requests
import pandas as pd
from sqlalchemy import create_engine
import logging
from datetime import datetime

# Configuración
LAT = -33.4489
LON = -70.6693
START_DATE = "2020-01-01"
END_DATE = datetime.now().strftime("%Y-%m-%d")
DB_URL = 'postgresql://postgres:password@localhost:5433/traffic_risk_db'
TABLE_NAME = 'weather_history'

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def fetch_weather_history():
    logger.info(f"Descargando clima para Santiago ({LAT}, {LON}) desde {START_DATE} hasta {END_DATE}...")
    
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "hourly": ["temperature_2m", "precipitation", "rain", "weathercode", "visibility"],
        "timezone": "America/Santiago"
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        # Procesar hourly dict
        hourly = data['hourly']
        df = pd.DataFrame(hourly)
        
        # Renombrar columnas para simplicidad
        df.rename(columns={
            'time': 'timestamp',
            'temperature_2m': 'temperature',
            'weathercode': 'condition_code'
        }, inplace=True)
        
        logger.info(f"Datos descargados: {len(df)} registros.")
        return df
        
    except Exception as e:
        logger.error(f"Error descargando clima: {e}")
        return pd.DataFrame()

def save_to_db(df):
    if df.empty:
        logger.warning("DataFrame vacío, nada que guardar.")
        return
        
    engine = create_engine(DB_URL)
    
    # Asegurar tipos
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    logger.info(f"Guardando {len(df)} registros en tabla {TABLE_NAME}...")
    df.to_sql(TABLE_NAME, engine, if_exists='replace', index=False)
    logger.info("Guardado exitoso.")

def main():
    df = fetch_weather_history()
    save_to_db(df)

if __name__ == "__main__":
    main()
