import pandas as pd

f = 'accidentes/data/os2_sin_2025_06.xlsx'
print(f"--- Debug Values {f} ---")
df = pd.read_excel(f)
print("Columns:", df.columns.tolist())
if 'COMUNA' in df.columns:
    vals = df['COMUNA'].unique()
    print(f"Unique Comunas ({len(vals)}):")
    print(vals[:20])
else:
    print("COMUNA col missing!")
