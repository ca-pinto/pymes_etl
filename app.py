from pathlib import Path
import pandas as pd
import streamlit as st
from etl.pipeline import procesar

st.set_page_config(page_title="ETL para PYMEs", layout="wide")
st.title("ETL para PYMEs")
st.caption("Sube un archivo de ventas en CSV, JSON o XML y obtén una tabla limpia con su reporte de calidad.")


@st.cache_data(show_spinner="Procesando el archivo...")
def procesar_cacheado(nombre, contenido):
    return procesar(nombre, contenido)

@st.cache_data(show_spinner="Preparando la descarga...")
def a_csv(nombre, contenido):
    limpio, _ = procesar_cacheado(nombre, contenido)
    return limpio.to_csv(index=False).encode("utf-8-sig") 

archivo = st.file_uploader("Sube un archivo", type=["csv", "json", "xml"])
if archivo is None:
    st.info("Sube un archivo para empezar.")
    st.stop()

contenido = archivo.getvalue()

try:
    limpio, reporte = procesar_cacheado(archivo.name, contenido)
except ValueError as e:
    st.error(str(e))
    st.stop()
except Exception as e:
    st.error(f"No se pudo procesar el archivo: {e}")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Filas leidas", f"{reporte['filas_leidas']:,}")
c2.metric("Filas validas", f"{reporte['filas_validas']:,}")
c3.metric("Descartadas", f"{reporte['filas_leidas'] - reporte['filas_validas']:,}")
c4.metric("Tiempo", f"{reporte['segundos']} s")

tab1, tab2 = st.tabs(["Reporte de calidad", "Datos limpios"])

with tab1:
    secciones = [
        ("Correcciones aplicadas", "correcciones", "No hizo falta ninguna correccion."),
        ("Filas descartadas", "descartes", "No se descarto ninguna fila."),
        ("Avisos", "avisos", "Sin avisos."),
    ]
    for titulo, clave, mensaje_vacio in secciones:
        st.subheader(titulo)
        if reporte[clave]:
            st.table(pd.Series(reporte[clave], name="cantidad"))
        else:
            st.success(mensaje_vacio)

    st.subheader("Columnas reconocidas")
    st.table(pd.DataFrame({
        "Columna original": list(reporte["mapeo"].keys()),
        "Columna estándar": list(reporte["mapeo"].values()),
    }))

    st.subheader("Columnas ignoradas")
    if reporte["columnas_ignoradas"]:
        st.write(", ".join(map(str, reporte["columnas_ignoradas"])))
    else:
        st.success("Ninguna: todas las columnas del archivo se reconocieron.")
with tab2:
    st.write(f"Mostrando las primeras 1,000 filas de {len(limpio):,}.")
    st.dataframe(limpio.head(1000))
    st.download_button(
        "Descargar CSV limpio",
        a_csv(archivo.name, contenido),
        f"{Path(archivo.name).stem}_limpio.csv",
        "text/csv",
    )