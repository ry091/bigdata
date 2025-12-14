import json
import time
import requests
from kafka import KafkaProducer
import logging
import sys
from datetime import datetime

# Configuración
KAFKA_BOOTSTRAP_SERVERS = ['localhost:9093']
TOPIC_NAME = 'bus-positions'
API_URL = "https://velocidades.seguimos.cl/?all-buses-data=1"


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def create_producer():
    try:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
            value_serializer=lambda v: json.dumps(v).encode('utf-8'),
            api_version_auto_timeout_ms=5000, 
            request_timeout_ms=5000
        )
        logger.info("Kafka conectado.")
        return producer
    except Exception as e:
        logger.error(f"Error crítico conectando a Kafka: {e}")
        return None

def fetch_bus_data():
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://velocidades.seguimos.cl/'
        }
        response = requests.get(API_URL, headers=headers, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            bus_list = []
            
            # Verificar estructura GeoJSON
            if 'geojson' in data and 'features' in data['geojson']:
                features = data['geojson']['features']
            elif 'features' in data: 
                features = data['features']
            else:
                logger.warning("Estructura JSON desconocida")
                return []

            current_time = time.time()
            
            for feature in features:
                props = feature.get('properties', {})
                geom = feature.get('geometry', {})
                coords = geom.get('coordinates', [0, 0])
                
                try:
                    ts_str = props.get('timestamp')
                    ts_epoch = current_time 
                    ts_epoch = current_time 
                except:
                    ts_epoch = current_time

                bus_data = {
                    "bus_id": props.get('license_plate', 'UNKNOWN'),
                    "route_id": props.get('route_code', 'UNKNOWN'),
                    "lat": coords[1],
                    "lon": coords[0],
                    "speed": float(props.get('speed', 0)),
                    "operator": props.get('operator'),
                    "timestamp": ts_epoch,
                    "source": "seguimos_scraping"
                }
                bus_list.append(bus_data)
            
            logger.info(f"Recuperados {len(bus_list)} vehículos desde Seguimos.")
            return bus_list
        else:
            logger.error(f"Error HTTP {response.status_code}: {response.text[:100]}")
            return []
            
    except Exception as e:
        logger.error(f"Error obteniendo datos: {e}")
        return []

def run_producer():
    producer = create_producer()
    if not producer:
        return

    while True:
        start_time = time.time()
        data = fetch_bus_data()
        
        if data:
            count = 0
            for bus in data:
                producer.send(TOPIC_NAME, bus)
                count += 1
            
            producer.flush()
            logger.info(f"Ciclo completado: {count} eventos enviados a Kafka.")
        

        elapsed = time.time() - start_time
        sleep_time = max(10, 30 - elapsed)
        logger.info(f"esperando {sleep_time:.2f} segundos...")
        time.sleep(sleep_time)

if __name__ == "__main__":
    run_producer()
