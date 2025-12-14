import xml.etree.ElementTree as ET
import psycopg2
from sqlalchemy import create_engine
import logging

# Config
OSM_FILE = 'scripts/db/santiago.osm'
DB_URL = "postgresql://postgres:password@localhost:5433/traffic_risk_db"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def import_semaforos():
    logger.info("Iniciando extracción de Semáforos desde OSM...")
    
    # Init DB Table
    conn = psycopg2.connect(dsn="postgresql://postgres:password@localhost:5433/traffic_risk_db")
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS semaforos;")
    cur.execute("""
        CREATE TABLE semaforos (
            id_osm BIGINT,
            tipo VARCHAR(50),
            geom GEOMETRY(Point, 4326)
        );
    """)
    conn.commit()
    
    # XML Streaming Parsing
    context = ET.iterparse(OSM_FILE, events=('start', 'end'))
    context = iter(context)
    _, root = next(context)
    
    buffer = []
    count = 0
    
    for event, elem in context:
        if event == 'end' and elem.tag == 'node':
            tags = { tag.attrib['k']: tag.attrib['v'] for tag in elem.findall('tag') }
            
            # Check Condition: highway=traffic_signals
            if tags.get('highway') == 'traffic_signals':
                lat = float(elem.attrib['lat'])
                lon = float(elem.attrib['lon'])
                node_id = int(elem.attrib['id'])
                
                # Insert Geometry Point
                buffer.append((node_id, 'traffic_signals', lon, lat))
                count += 1
                
            elem.clear() # Free memory
            
            # Batch Insert
            if len(buffer) >= 1000:
                values_str = ",".join([f"({nid}, '{t}', ST_SetSRID(ST_Point({lon}, {lat}), 4326))" for nid, t, lon, lat in buffer])
                cur.execute(f"INSERT INTO semaforos (id_osm, tipo, geom) VALUES {values_str};")
                conn.commit()
                buffer = []
                
    # Insert remaining
    if buffer:
        values_str = ",".join([f"({nid}, '{t}', ST_SetSRID(ST_Point({lon}, {lat}), 4326))" for nid, t, lon, lat in buffer])
        cur.execute(f"INSERT INTO semaforos (id_osm, tipo, geom) VALUES {values_str};")
        conn.commit()

    logger.info(f"Finalizado. Insertados {count} semáforos.")
    cur.close()
    conn.close()

if __name__ == "__main__":
    import_semaforos()
