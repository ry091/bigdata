import time
import json
import logging
import pandas as pd
import numpy as np
from scipy.spatial import cKDTree
from sqlalchemy import create_engine, text
from kafka import KafkaConsumer

# --- Configuración ---
DB_URL = "postgresql://postgres:password@localhost:5433/traffic_risk_db" # Conexión Local
KAFKA_BOOTSTRAP = "localhost:9093"
TOPIC = "bus-positions"
BATCH_WINDOW = 5 # Segundos
KNN_TOLERANCE = 0.005 # ~500m (grados aprox)

# Configurar Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TrafficMonitor:
    def __init__(self):
        self.engine = create_engine(DB_URL)
        self.road_df = None
        self.tree = None
        self.consumer = None
        
    def load_road_network(self):
        """Carga la red vial y construye el KDTree"""
        logger.info("Cargando red vial desde PostGIS...")
        query = """
        SELECT w.gid as edge_id, w.maxspeed_forward, c.tag_value, st_y(st_centroid(w.the_geom)) as lat, st_x(st_centroid(w.the_geom)) as lon
        FROM ways w
        JOIN configuration c ON w.tag_id = c.tag_id
        """
        try:
            self.road_df = pd.read_sql(query, self.engine)
            
            # Definir defaults por tipo de via (km/h)
            defaults = {
                'motorway': 100, 'trunk': 80, 'primary': 60, 
                'secondary': 50, 'tertiary': 50, 'residential': 30, 
                'living_street': 20, 'service': 20, 'unclassified': 40
            }
            
            # Funcion para llenar nulos
            def fill_speed(row):
                if pd.notnull(row['maxspeed_forward']): return float(row['maxspeed_forward'])
                return defaults.get(row['tag_value'], 30.0) # Default general 30

            self.road_df['maxspeed'] = self.road_df.apply(fill_speed, axis=1)
            
            # Construir Arbol
            coords = list(zip(self.road_df.lat, self.road_df.lon))
            self.tree = cKDTree(coords)
            logger.info(f"Red vial cargada: {len(self.road_df)} segmentos. KDTree listo.")
        except Exception as e:
            logger.error(f"Error cargando mapa: {e}")
            raise

    def init_kafka(self):
        logger.info(f"Conectando a Kafka {KAFKA_BOOTSTRAP}...")
        self.consumer = KafkaConsumer(
            TOPIC,
            bootstrap_servers=KAFKA_BOOTSTRAP,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            group_id='risk-monitor-group-v2', # Nuevo group ID para forzar offset reset
            auto_offset_reset='earliest' 
        )
        logger.info("Kafka Consumer conectado.")

    def get_color(self, avg_speed, limit_speed):
        if limit_speed <= 0: limit_speed = 50
        ratio = avg_speed / limit_speed
        
        if ratio >= 0.8: return 'verde', 0.0
        elif 0.5 <= ratio < 0.8: return 'amarillo', 0.3
        elif 0.2 <= ratio < 0.5: return 'rojo', 0.7
        else: return 'negro', 1.0

    def process_batch(self, messages):
        if not messages: return
        
        # Convertir a DataFrame
        df = pd.DataFrame(messages)
        
        # Filtrar invalidos
        df = df.dropna(subset=['lat', 'lon', 'speed'])
        if df.empty: return


        coords = list(zip(df.lat, df.lon))
        distances, indices = self.tree.query(coords)
        
        # Asignar resultados
        df['dist'] = distances
        df['edge_idx'] = indices
        
        # Filtrar por distancia (tolerancia)
        valid_mask = df['dist'] <= KNN_TOLERANCE
        matched_df = df[valid_mask].copy()
        
        if matched_df.empty:
            logger.warning(f"Batch de {len(df)} buses descartado completo por tolerancia espacial.")
            return

        matched_df['edge_id'] = self.road_df.iloc[matched_df['edge_idx']]['edge_id'].values
        
        # Agrupar por calle
        stats = matched_df.groupby('edge_id').agg(
            avg_speed_kph=('speed', 'mean'),
            bus_count=('bus_id', 'count')
        ).reset_index()
        
        stats = stats.merge(self.road_df[['edge_id', 'maxspeed']], on='edge_id', how='left')
        
        # Calcular Riesgo
        results = []
        for _, row in stats.iterrows():
            color, risk = self.get_color(row['avg_speed_kph'], row['maxspeed'])
            results.append({
                'edge_id': int(row['edge_id']),
                'congestion_level': color,
                'avg_speed': float(row['avg_speed_kph']),
                'bus_count': int(row['bus_count']),
                'risk_score': float(risk)
            })
            
        self.save_to_db(results)

    def save_to_db(self, data):
        if not data: return
        
        logger.info(f"Actualizando {len(data)} segmentos en DB...")
        with self.engine.connect() as conn:
            # Usando transaccion para UPSERT masivo
            trans = conn.begin()
            try:
                for row in data:
                    sql = text("""
                        INSERT INTO live_traffic (edge_id, congestion_level, avg_speed, bus_count, risk_score, last_update)
                        VALUES (:eid, :cong, :speed, :cnt, :risk, NOW())
                        ON CONFLICT (edge_id) 
                        DO UPDATE SET 
                            congestion_level = EXCLUDED.congestion_level,
                            avg_speed = EXCLUDED.avg_speed,
                            bus_count = EXCLUDED.bus_count,
                            risk_score = EXCLUDED.risk_score,
                            last_update = NOW();
                    """)
                    conn.execute(sql, {
                        "eid": row['edge_id'], "cong": row['congestion_level'], 
                        "speed": row['avg_speed'], "cnt": row['bus_count'], "risk": row['risk_score']
                    })
                trans.commit()
            except Exception as e:
                trans.rollback()
                logger.error(f"Error escribiendo a DB: {e}")

    def run(self):
        self.load_road_network()
        self.init_kafka()
        
        logger.info(f"Monitor Iniciado. Ventana de proceso: {BATCH_WINDOW}s")
        
        buffer = []
        last_process_time = time.time()
        
        try:
            # Loop infinito eficiente
            for message in self.consumer:
                buffer.append(message.value)
                
                # Check tiempo
                now = time.time()
                if now - last_process_time >= BATCH_WINDOW:
                    logger.info(f"Procesando ventana: {len(buffer)} eventos.")
                    self.process_batch(buffer)
                    buffer = [] # Limpiar
                    last_process_time = now
                    
        except KeyboardInterrupt:
            logger.info("Deteniendo monitor...")
        except Exception as e:
            logger.error(f"Error critico: {e}")
        finally:
            if self.consumer: self.consumer.close()

if __name__ == "__main__":
    monitor = TrafficMonitor()
    monitor.run()
