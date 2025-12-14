import holidays
from datetime import date

# Verificar Feriados Chile
cl_holidays = holidays.CL(years=[2023, 2024])

print("--- Verificacion de Feriados (Chile) ---")
test_dates = [
    '2024-01-01', # Año Nuevo
    '2024-09-18', # Fiestas Patrias
    '2024-09-19', # Glorias del Ejercito
    '2024-12-25', # Navidad
    '2024-05-23'  # Dia X normal
]

for d_str in test_dates:
    d = date.fromisoformat(d_str)
    es_feriado = d in cl_holidays
    nombre = cl_holidays.get(d) if es_feriado else "No es feriado"
    print(f"{d_str}: {es_feriado} -> {nombre}")
