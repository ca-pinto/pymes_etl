from pathlib import Path
from etl.pipeline import procesar

for nombre in ["muestra_json.json", "muestra_xml.xml", "Dataset3.csv"]:
    limpio, reporte = procesar(nombre, Path("datos_muestra", nombre).read_bytes())
    print(f"{nombre}: {reporte['filas_leidas']:,} -> {reporte['filas_validas']:,} filas | "
          f"{reporte['segundos']} s | ignoradas: {reporte['columnas_ignoradas']}")

for malo in [("raro.csv", b"a,b\n1,2\n"), ("datos.pdf", b"x")]:
    try:
        procesar(*malo)
    except ValueError as e:
        print("Error esperado:", e)