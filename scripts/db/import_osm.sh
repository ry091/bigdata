#!/bin/bash
set -e

# Configuración
DB_NAME="traffic_risk_db"
DB_USER="postgres"
DB_HOST="localhost"
DB_PORT="5432"
OSM_URL="https://download.geofabrik.de/south-america/chile-latest.osm.pbf"
OSM_FILE="chile-latest.osm.pbf"
SANTIAGO_OSM="santiago.osm"
MAP_CONFIG="mapconfig.xml"


GREEN='\033[0;32m'
NC='\033[0m'

echo -e "${GREEN}=== Inicio del proceso de importación de Grafo Vial para Santiago ===${NC}"

if ! command -v osm2pgrouting &> /dev/null; then
    echo "Error: osm2pgrouting no está instalado."
    echo "Instálalo con: sudo apt install osm2pgrouting"
    exit 1
fi

if ! command -v osmium &> /dev/null; then
    echo "Advertencia: 'osmium-tool' no encontrado. Se recomienda para recortar el mapa."
    echo "Se intentará continuar, pero el rendimiento puede verse afectado al procesar todo Chile."
fi

# 2. Descargar Datos (Geofabrik Chile)
if [ -f "$OSM_FILE" ]; then
    # Verificar tamaño (si es menor a 100MB, probablemente incompleto)
    FILESIZE=$(stat -c%s "$OSM_FILE")
    if [ "$FILESIZE" -lt 100000000 ]; then
        echo "Archivo PBF parece corrupto/incompleto ($FILESIZE bytes). Borrando..."
        rm "$OSM_FILE"
    fi
fi

if [ ! -f "$OSM_FILE" ]; then
    echo "Descargando mapa de Chile..."
    wget -c "$OSM_URL" -O "$OSM_FILE"
else
    echo "Archivo PBF ya existe y parece válido."
fi

if [ ! -f "$SANTIAGO_OSM" ] || [ ! -s "$SANTIAGO_OSM" ]; then
    echo "Extrayendo Región Metropolitana..." 
    if command -v osmium &> /dev/null; then
        echo "Estrategia COMPLETA: Todas las vías (RM)"
        
        # 3.1 Filtrar TODAS las vias transitables
        # Incluye: secondary, tertiary, residential, living_street, service, unclassified
        TEMP_CHILE="chile_full_roads.osm.pbf"
        echo "Filtrando red vial completa..."
        osmium tags-filter "$OSM_FILE" w/highway=motorway,trunk,primary,secondary,tertiary,unclassified,residential,living_street,service -o "$TEMP_CHILE" --overwrite

        # 3.2 Extraer Santiago/RM y convertir a XML
        # Intentaremos usar el BBOX amplio de la RM: -71.8,-34.3,-69.7,-32.9
        # Si falla por memoria, tendremos que reducirlo.
        echo "Extrayendo RM y convirtiendo a XML..."
        osmium extract -b -71.8,-34.3,-69.7,-32.9 "$TEMP_CHILE" -o "$SANTIAGO_OSM" --overwrite
        
        # Limpiar
        rm "$TEMP_CHILE"
    else
        echo "Error: Se requiere 'osmium-tool'. Instala: sudo apt install osmium-tool"
        exit 1
    fi
else
    echo "Mapa de Santiago detectado (Tamaño: $(du -h $SANTIAGO_OSM | cut -f1))"
fi

if [ ! -s "$SANTIAGO_OSM" ]; then
    echo "Error: El archivo $SANTIAGO_OSM está vacío. Falló la extracción."
    exit 1
fi

if [ ! -f "$MAP_CONFIG" ]; then
    echo "Descargando mapconfig.xml estándar..."
    wget -q https://raw.githubusercontent.com/pgRouting/osm2pgrouting/master/mapconfig.xml -O "$MAP_CONFIG"
fi

# Ejecutar osm2pgrouting
echo -e "${GREEN}Ejecutando osm2pgrouting contra Docker (localhost:5433)...${NC}"

PGPASSWORD=password osm2pgrouting \
    -f "$PWD/$SANTIAGO_OSM" \
    -c "$PWD/$MAP_CONFIG" \
    -d "$DB_NAME" \
    -U "$DB_USER" \
    -h 127.0.0.1 \
    -p 5433 \
    -W password \
    --clean

echo -e "${GREEN}Importación finalizada.${NC}"
