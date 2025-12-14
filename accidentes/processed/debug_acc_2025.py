import pandas as pd
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

COLUMN_MAP = {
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
    'RACA', 'SAN JOAQUIN', 'SAN MIGUEL', 'SAN RAMON', 'LA GRANJA', 'LA PINTANA',
    'EL BOSQUE', 'LA CISTERNA', 'LO ESPEJO', 'PEDRO AGUIRRE CERDA', 'CERRILLOS',
    'SAN BERNARDO', 'PADRE HURTADO', 'PIRQUE', 'SAN JOSE DE MAIPO', 'COLINA', 
    'LAMPA', 'TIL TIL', 'ALHUE', 'CURACAVI', 'MARIA PINTO', 'MELIPILLA', 'SAN PEDRO',
    'TALAGANTE', 'EL MONTE', 'ISLA DE MAIPO', 'PEÑAFLOR', 'BUIN', 'CALERA DE TANGO', 'PAINE'
]

def debug_file():
    f = 'accidentes/data/os2_acc_2025_01.xlsx'
    print(f"--- Debugging {f} ---")
    df = pd.read_excel(f)
    print("Columns original:", df.columns.tolist())
    
    # Rename
    df.rename(columns=COLUMN_MAP, inplace=True)
    print("Columns renamed:", df.columns.tolist())
    
    # Check Comuna
    if 'comuna' in df.columns:
        df['comuna'] = df['comuna'].fillna('').astype(str).str.upper().str.strip()
        print("Sample comunas:", df['comuna'].unique()[:10])
        
        # Filter Logic
        mask = df['comuna'].isin(COMUNAS_RM)
        print(f"Rows before filter: {len(df)}")
        df_filtered = df[mask]
        print(f"Rows after comuna filter: {len(df_filtered)}")
        
        if df_filtered.empty:
            print("WARNING: All rows lost in comuna filter!")
    else:
        print("ERROR: 'comuna' column missing after rename")

    # Check Date
    if 'date' in df.columns and not df.empty:
        print("Sample dates raw:", df['date'].head().tolist())
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        print("Sample dates parsed:", df['date'].head().tolist())
        
        mask_date = df['date'] > '2000-01-01'
        df_final = df[mask_date]
        print(f"Rows after date filter: {len(df_final)}")
        
        if df_final.empty:
            print("WARNING: All rows lost in date filter!")

if __name__ == "__main__":
    debug_file()
