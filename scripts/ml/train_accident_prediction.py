import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
import joblib
import logging

# Config
DB_URL = "postgresql://postgres:password@localhost:5433/traffic_risk_db"
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger()

def load_data(engine):
    logger.info("Cargando datasets históricos...")
    
    # 1. Accidentes (Target)
    # Convertimos fecha texto a timestamp si es necesario, o extraemos directo
    query_acc = """
    SELECT fecha, hora, tipo_accidente, comuna, fallecidos, graves, menos_graves 
    FROM historial_accidentes 
    WHERE fecha >= '2019-01-01'
    """
    df_acc = pd.read_sql(query_acc, engine)
    df_acc['fecha'] = pd.to_datetime(df_acc['fecha'])
    
    # Crear Target: Severidad (0: Leve, 1: Grave/Fatal)
    df_acc['target_severidad'] = ((df_acc['fallecidos'] + df_acc['graves']) > 0).astype(int)
    
    # 2. Clima (Feature) - Agregado por dia
    # Schema: fecha_hora, temperatura, lluvia
    query_clima = """
    SELECT date(fecha_hora) as fecha, 
           MAX(temperatura) as temperature_2m_max, 
           SUM(lluvia) as rain_sum 
    FROM historial_clima 
    GROUP BY 1
    """
    df_clima = pd.read_sql(query_clima, engine)
    
    # Asegurar que fecha sea datetime para el merge
    df_clima['fecha'] = pd.to_datetime(df_clima['fecha'])
    
    # Join
    logger.info("Fusionando (Join) Accidentes + Clima...")
    df_merged = df_acc.merge(df_clima, on='fecha', how='left')
    
    # Llenar nulos de clima con media (por si faltan datos en alguna fecha)
    df_merged['rain_sum'] = df_merged['rain_sum'].fillna(0)
    df_merged['temperature_2m_max'] = df_merged['temperature_2m_max'].fillna(20)
    
    return df_merged

import holidays

# ... (imports)

def feature_engineering(df):
    df['mes'] = df['fecha'].dt.month
    df['dia_semana'] = df['fecha'].dt.dayofweek # 0=Monday
    df['es_finde'] = (df['dia_semana'] >= 5).astype(int)
    
    # Feriados 
    cl_holidays = holidays.CL()
    df['es_feriado'] = df['fecha'].apply(lambda x: 1 if x in cl_holidays else 0)
    
    def clean_hour(h):
        try:
            return int(str(h).split(':')[0])
        except:
            return 12 # Default
    df['hora_num'] = df['hora'].apply(clean_hour)
    
    # Variable 'Lluvia Significativa'
    df['lluvia_fuerte'] = (df['rain_sum'] > 5.0).astype(int)
    
    columns = ['mes', 'dia_semana', 'hora_num', 'es_finde', 'es_feriado', 'temperature_2m_max', 'rain_sum', 'lluvia_fuerte']
    return df[columns], df['target_severidad']

def train_model(X, y):
    logger.info(f"Entrenando Random Forest con {len(X)} registros...")
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    clf = RandomForestClassifier(n_estimators=50, max_depth=10, class_weight='balanced', random_state=42)
    clf.fit(X_train, y_train)
    
    logger.info("Modelo Entrenado. Evaluando...")
    y_pred = clf.predict(X_test)
    
    print("\nReporte de Clasificación (Predicción de Accidente Grave):")
    print(classification_report(y_test, y_pred))
    
    # Importancia de variables
    importances = clf.feature_importances_
    feature_names = X.columns
    print("\nImportancia de Variables (Drivers de Riesgo):")
    for name, imp in sorted(zip(feature_names, importances), key=lambda x: x[1], reverse=True):
        print(f"{name}: {imp:.4f}")
        
    return clf

if __name__ == "__main__":
    engine = create_engine(DB_URL)
    df = load_data(engine)
    X, y = feature_engineering(df)
    model = train_model(X, y)
    
    joblib.dump(model, 'risk_model.pkl')

