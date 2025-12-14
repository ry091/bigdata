import pandas as pd
import os
import glob
from sqlalchemy import create_engine
import logging
import unicodedata

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuración
RAW_DIR = 'accidentes/data'
DB_URL = 'postgresql://postgres:password@localhost:5433/traffic_risk_db'
TABLE_NAME = 'historial_accidentes'

# Column Mappings (Normalized Name <- Original Names)
COLUMN_MAP = {
    'Idaccidente': 'accident_id',
    'Fecha': 'date',
    'Hora': 'time',
    'Nomcomuna': 'comuna',   # 2024
    'Comuna': 'comuna',      # 2021 
    'Calleuno': 'street_1',
    'Calledos': 'street_2',
    'Frentenumero': 'number',
    'Fallecidos': 'deaths',
    'Muertos': 'deaths',     # 2021
    'Graves': 'injured_critical',
    'M/Grave': 'injured_serious',
    'Leves': 'injured_mild',
    'Ilesos': 'uninjured',
    'Tipoaccdte': 'type',
    'Accdtes.': 'type',      # 2021
    'Causa': 'cause',
    'Causas': 'cause',       # 2021
    'Región': 'region',
    'Region': 'region',
    
    # Mapeos para archivos SIN (2025) - Mayúsculas
    'ID': 'accident_id',
    'FECHA': 'date',
    'HORA': 'time',
    'COMUNA': 'comuna',
    'CALLE_1': 'street_1',
    'CALLE_2': 'street_2',
    'FALLECIDO': 'deaths',
    'GRAVE': 'injured_critical',
    'M/GRAVE': 'injured_serious',
    'LEVE': 'injured_mild',
    'ILESO': 'uninjured',
    'TIPO': 'type',
    'CAUSA': 'cause'
}

COMUNAS_RM = [
    'SANTIAGO', 'PROVIDENCIA', 'LAS CONDES', 'ÑUÑOA', 'VITACURA', 'LO BARNECHEA',
    'LA REINA', 'MACUL', 'PEÑALOLEN', 'LA FLORIDA', 'PUENTE ALTO', 'MAIPU',
    'ESTACION CENTRAL', 'QUINTA NORMAL', 'CERRO NAVIA', 'PUDAHUEL', 'LO PRADO',
    'RECOLETA', 'INDEPENDENCIA', 'CONCHALI', 'HUECHURABA', 'QUILICURA', 
    'RENCA', 'SAN JOAQUIN', 'SAN MIGUEL', 'SAN RAMON', 'LA GRANJA', 'LA PINTANA',
    'EL BOSQUE', 'LA CISTERNA', 'LO ESPEJO', 'PEDRO AGUIRRE CERDA', 'CERRILLOS',
    'SAN BERNARDO', 'PADRE HURTADO', 'PIRQUE', 'SAN JOSE DE MAIPO', 'COLINA', 
    'LAMPA', 'TIL TIL', 'ALHUE', 'CURACAVI', 'MARIA PINTO', 'MELIPILLA', 'SAN PEDRO',
    'TALAGANTE', 'EL MONTE', 'ISLA DE MAIPO', 'PEÑAFLOR', 'BUIN', 'CALERA DE TANGO', 'PAINE'
]

def clean_time(t):
    try:
        if pd.isna(t): return None
        
        # Si ya es objeto time o datetime
        if hasattr(t, 'hour'):
            return t.strftime('%H:%M:%S')
            
        # Si es string
        if isinstance(t, str):
            return t.strip()
            
        # Si es float (Formato Excel: fracción de día)
        if isinstance(t, (int, float)):
            total_seconds = int(round(t * 24 * 3600))
            hours, remainder = divmod(total_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            return f"{hours:02}:{minutes:02}:{seconds:02}"
            
        return str(t)
    except:
        return None

def normalize_comuna(c):
    if isinstance(c, str):
        c = c.upper().strip()
        # Eliminar tildes
        c = ''.join(char for char in unicodedata.normalize('NFD', c) if unicodedata.category(char) != 'Mn')
        return c
    return str(c)

def process_file(filepath):
    logger.info(f"Procesando {os.path.basename(filepath)}...")
    
    # Detectar engine
    engine = 'openpyxl' if filepath.endswith('.xlsx') else 'pyxlsb'
    
    try:
        df = pd.read_excel(filepath, engine=engine)
        logger.info(f"[{os.path.basename(filepath)}] Leidas {len(df)} filas. Cols: {df.columns.tolist()[:5]}...")
        
        # Renombrar columnas
        df.rename(columns=COLUMN_MAP, inplace=True)
        # logger.info(f"[{os.path.basename(filepath)}] Rename OK. Cols: {df.columns.tolist()}") # Verbose
        
        # Eliminar columnas duplicadas (mantener la primera aparición)
        df = df.loc[:, ~df.columns.duplicated()]
        
        # Asegurar que todas las columnas objetivo existan (para evitar errores de esquema en append)
        all_target_cols = list(set(COLUMN_MAP.values()))
        for col in all_target_cols:
            if col not in df.columns:
                df[col] = None 

        # Normalizar Comuna (Mayúsculas)
        if 'comuna' in df.columns:
            df['comuna'] = df['comuna'].apply(normalize_comuna)

        # Normalizar Tiempo
        if 'time' in df.columns:
            df['time'] = df['time'].apply(clean_time)

        # Filtrar solo Region Metropolitana
        # Filtrar solo Region Metropolitana
        filtered_by_region = False
        if 'region' in df.columns and df['region'].notna().any():
            df['region'] = df['region'].astype(str).str.upper()
            original_len = len(df)
            df = df[df['region'].str.contains('METROPOLITANA', na=False) | (df['region'] == '13')]
            if len(df) > 0:
                filtered_by_region = True
            elif original_len > 0:
                # Si region filtro todo pero existia, quizas fallamos. Pero asumimos que si hay columna region, es la mandatoria.
                # A menos que sea un falso positivo (pocas filas con region). 
                # Mejor strategy: Si region existe y tiene datos, confiamos.
                filtered_by_region = True

        if not filtered_by_region and 'comuna' in df.columns:
             # Filtrar usando la columna ya normalizada
             df_before_len = len(df)
             # sample_comunas = df['comuna'].unique()[:5]
             df = df[df['comuna'].isin(COMUNAS_RM)]
             
             if len(df) == 0 and df_before_len > 0:
                 pass # Warning ya no necesario si funciona
                 # logger.warning(f"Filtro Comuna descartó TODO. Muestra: {sample_comunas}")
        
        # Seleccionar solo las columnas finales ordenadas (opcional pero ordenado)
        df = df[all_target_cols]

      
        df.fillna({
            'deaths': 0, 'injured_critical': 0, 
            'street_1': 'DESCONOCIDO', 'number': ''
        }, inplace=True)
        
        return df
        
    except Exception as e:
        logger.error(f"Fallo en {filepath}: {e}")
        return pd.DataFrame()

def main():
    all_files = glob.glob(os.path.join(RAW_DIR, "os2*"))
    logger.info(f"Encontrados {len(all_files)} archivos de accidentes.")
    
    engine = create_engine(DB_URL)
    
    first = True
    total_rows = 0
    
    for f in all_files:
        filename = os.path.basename(f)
        df_clean = process_file(f)
        if df_clean.empty: 
            logger.warning(f"DataFrame vacío tras procesamiento inicial para {filename}")
            continue
        
        # Standardizar tipos
        df_clean['date'] = pd.to_datetime(df_clean['date'], errors='coerce')
        
        # Filtro Anti-Error 1970 (Usuario reportó anomalias)
        before_date = len(df_clean)
        df_clean = df_clean[df_clean['date'] > '2000-01-01']
        logger.info(f"Filas tras filtro Fecha ({filename}): {len(df_clean)} (descartadas {before_date - len(df_clean)})")
        
        if df_clean.empty: 
            logger.warning(f"DataFrame vacío para {filename}")
            continue
        
        # Append to DB
        action = 'replace' if first else 'append'
        df_clean.to_sql(TABLE_NAME, engine, if_exists=action, index=False)
        
        count = len(df_clean)
        total_rows += count
        logger.info(f"Cargadas {count} filas a DB.")
        first = False 
        

if __name__ == "__main__":
    main()
