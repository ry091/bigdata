import holidays
import pandas as pd
from sqlalchemy import create_engine
import logging

# Configuración
DB_URL = 'postgresql://postgres:password@localhost:5433/traffic_risk_db'
TABLE_NAME = 'holidays'
YEARS = range(2020, 2026)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def generate_holidays():    
    cl_holidays = holidays.CL(years=YEARS)
    
    data = []
    for date, name in cl_holidays.items():
        data.append({
            'date': date,
            'name': name,
            'is_irrenunciable': False
        })
    
    df = pd.DataFrame(data)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')
    
    return df

def save_to_db(df):
    if df.empty:
        logger.warning("DataFrame vacío.")
        return
        
    engine = create_engine(DB_URL)
    df.to_sql(TABLE_NAME, engine, if_exists='replace', index=False)
   

def main():
    df = generate_holidays()
    save_to_db(df)

if __name__ == "__main__":
    main()
