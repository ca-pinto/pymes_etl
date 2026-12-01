import time

from etl.lectores import leer_archivo
from etl.mapeo import mapear_columnas, ESQUEMA
from etl.limpieza import limpiar

def procesar(nombre: str, contenido: bytes):
    inicio = time.perf_counter()
    crudo = leer_archivo(nombre, contenido)
    df, mapeo, ignoradas = mapear_columnas(crudo)

    faltantes = [c for c in ESQUEMA if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan las siguientes columnas: {','.join(faltantes)}")

    df = df[ESQUEMA]

    limpio, reporte = limpiar(df)
    reporte["archivo"] = nombre
    reporte["mapeo"] = mapeo
    reporte["columnas_ignoradas"] = ignoradas
    reporte["segundos"] = round(time.perf_counter() - inicio, 2)
    
    return limpio, reporte