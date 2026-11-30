from pathlib import Path
import pandas as pd
from etl.lectores import leer_archivo
from etl.mapeo import mapear_columnas
from etl.limpieza import limpiar

df = leer_archivo("Dataset3.csv", Path("datos_muestra/Dataset3.csv").read_bytes())
df, _, _ = mapear_columnas(df)
muestra = df.head(1000)

exactas = muestra.iloc[:3]                                          # 3 filas repetidas
conflicto = muestra.iloc[[10]].copy(); conflicto["ventas_retail"] = "99.00"
mes_malo = muestra.iloc[[20]].copy(); mes_malo["mes"] = "13"
sin_anio = muestra.iloc[[30]].copy(); sin_anio["anio"] = None

sucio = pd.concat([muestra, exactas, conflicto, mes_malo, sin_anio], ignore_index=True)
limpio, reporte = limpiar(sucio)

print("Filas:", reporte["filas_leidas"], "->", reporte["filas_validas"])
for clave, valor in reporte["descartes"].items():
    print(f"{valor:>6,}  DESCARTADAS: {clave}")
for clave, valor in reporte["avisos"].items():
    print(f"{valor:>6,}  AVISO: {clave}")