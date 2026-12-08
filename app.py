import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from etl import eda
from etl.mapeo import ESQUEMA
from etl.pipeline import procesar

APP_NAME = "SalesLens"
APP_ICON = "🔎"

NIGHT_OWL = {
    "bg": "#011627", "bg_alt": "#0B2942", "grid": "#1D3B53", "text": "#D6DEEB",
    "blue": "#82AAFF", "cyan": "#7FDBCA", "purple": "#C792EA", "green": "#ADDB67",
    "yellow": "#ECCC8D", "orange": "#F78C6C", "red": "#EF5350",
}
pio.templates["night_owl"] = go.layout.Template(layout=go.Layout(
    paper_bgcolor=NIGHT_OWL["bg"], plot_bgcolor=NIGHT_OWL["bg"],
    font=dict(color=NIGHT_OWL["text"]),
    colorway=[NIGHT_OWL[c] for c in ("blue", "cyan", "purple", "green", "yellow", "orange", "red")],
    xaxis=dict(gridcolor=NIGHT_OWL["grid"], zerolinecolor=NIGHT_OWL["grid"]),
    yaxis=dict(gridcolor=NIGHT_OWL["grid"], zerolinecolor=NIGHT_OWL["grid"]),
))
pio.templates.default = "night_owl"

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="wide")
st.title(f"{APP_ICON} {APP_NAME}")
st.caption("Sube archivos de ventas en CSV, JSON o XML: se limpian, se consolidan y se analizan.")


@st.cache_data(show_spinner="Procesando archivos...")
def procesar_cacheado(nombre, contenido):
    return procesar(nombre, contenido)


@st.cache_data(show_spinner="Consolidando archivos...")
def cargar(entradas):
    """Procesa cada archivo y los une. Devuelve (tabla, resumen por archivo, duplicados entre archivos)."""
    tablas, resumenes = [], []
    for nombre, contenido in entradas:
        try:
            limpio, reporte = procesar_cacheado(nombre, contenido)
        except Exception as e:  
            resumenes.append({"archivo": nombre, "error": str(e), "reporte": None})
            continue
        resumenes.append({"archivo": nombre, "error": None, "reporte": reporte})
        tablas.append(limpio.assign(archivo=nombre))
    if not tablas:
        return None, resumenes, 0
    combinado = pd.concat(tablas, ignore_index=True)
    antes = len(combinado)
    combinado = combinado.drop_duplicates(subset=ESQUEMA).reset_index(drop=True)
    return combinado, resumenes, antes - len(combinado)


st.cache_data(show_spinner="Calculando el análisis...")
def analisis(entradas, desde=None, hasta=None):
    df, _, _ = cargar(entradas)
    if desde is not None and hasta is not None:
        periodo = (df["anio"] * 12 + df["mes"]).astype(int)
        df = df[periodo.between(desde, hasta)]
    m = eda.mensual(df)
    return {
        "kpis": {
            "filas": len(df), "productos": int(df["codigo_producto"].nunique()),
            "proveedores": int(df["proveedor"].nunique()), "meses": len(m),
        },
        "mensual": m,
        "mensual_completo": eda.mensual_completo(m),
        "cobertura": eda.cobertura(df),
        "tipo": eda.por_tipo(df),
        "creditos": eda.creditos(df),
        "prov_retail": eda.top_proveedores(df, 10, "ventas_retail"),
        "prov_almacen": eda.top_proveedores(df, 10, "ventas_almacen"),
    }


@st.cache_data(show_spinner="Calculando el perfil de cada producto...")
def perfil(entradas_sel, minimo_meses):
    df, _, _ = cargar(entradas_sel)
    return eda.perfil_productos(df, minimo_meses)


@st.cache_data(show_spinner="Calculando la curva de k...")
def curva(entradas_sel, minimo_meses):
    return eda.curva_k(perfil(entradas_sel, minimo_meses))


@st.cache_data(show_spinner="Segmentando productos...")
def segmentar(entradas_sel, minimo_meses, k):
    return eda.segmentar_productos(perfil(entradas_sel, minimo_meses), k)


@st.cache_data(show_spinner="Preparando la descarga...")
def a_csv(entradas):
    df, _, _ = cargar(entradas)
    return df.drop(columns="archivo").to_csv(index=False).encode("utf-8-sig")


def mostrar_reporte(reporte):
    """Correcciones, descartes, avisos y columnas de un archivo procesado."""
    secciones = [
        ("Correcciones aplicadas", "correcciones", "No hizo falta ninguna corrección."),
        ("Filas descartadas", "descartes", "No se descartó ninguna fila."),
        ("Avisos", "avisos", "Sin avisos."),
    ]
    for titulo, clave, vacio in secciones:
        st.markdown(f"**{titulo}**")
        if reporte[clave]:
            st.table(pd.Series(reporte[clave], name="cantidad"))
        else:
            st.success(vacio)
    st.markdown("**Columnas reconocidas**")
    st.table(pd.DataFrame({"Columna original": list(reporte["mapeo"].keys()),
                           "Columna estándar": list(reporte["mapeo"].values())}))
    if reporte["columnas_ignoradas"]:
        st.caption("Columnas ignoradas: " + ", ".join(map(str, reporte["columnas_ignoradas"])))


archivos = st.file_uploader("Sube uno o varios archivos (CSV, JSON o XML)",
                            type=["csv", "json", "xml"], accept_multiple_files=True)
if not archivos:
    st.info("Sube al menos un archivo para empezar.")
    st.stop()

entradas = tuple((a.name, a.getvalue()) for a in archivos)
combinado, resumenes, duplicados = cargar(entradas)

for r in resumenes:
    if r["error"]:
        st.error(f"{r['archivo']}: {r['error']}")
if combinado is None:
    st.stop()

ok = [r for r in resumenes if r["error"] is None]
datos = analisis(entradas)
k = datos["kpis"]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Archivos procesados", f"{len(ok)} de {len(resumenes)}")
c2.metric("Filas limpias", f"{k['filas']:,}")
c3.metric("Productos", f"{k['productos']:,}")
c4.metric("Proveedores", f"{k['proveedores']:,}")
c5.metric("Meses con datos", k["meses"])

tab_calidad, tab_datos, tab_eda, tab_pron, tab_seg = st.tabs(
    ["Calidad del ETL", "Datos limpios", "Exploración", "Pronóstico", "Segmentación de productos"])


with tab_calidad:
    resumen = pd.DataFrame([{
        "Archivo": r["archivo"], "Filas leídas": r["reporte"]["filas_leidas"],
        "Filas válidas": r["reporte"]["filas_validas"],
        "Descartadas": r["reporte"]["filas_leidas"] - r["reporte"]["filas_validas"],
        "Segundos": r["reporte"]["segundos"],
    } for r in ok])
    st.dataframe(resumen, hide_index=True)
    if duplicados:
        st.warning(f"Se eliminaron {duplicados:,} filas repetidas entre archivos.")
    for r in ok:
        with st.expander(r["archivo"]):
            mostrar_reporte(r["reporte"])

with tab_datos:
    st.write(f"{len(combinado):,} filas. Se muestran las primeras 1,000.")
    st.dataframe(combinado.drop(columns="archivo").head(1000))
    st.download_button("Descargar CSV limpio", a_csv(entradas), "datos_limpios.csv", "text/csv")

with tab_eda:
    periodos = sorted({int(p) for p in (combinado["anio"] * 12 + combinado["mes"])})
    etiquetas = [eda.etiqueta(p) for p in periodos]
    if len(etiquetas) > 1:
        rango = st.select_slider("Rango de fechas", options=etiquetas,
                                 value=(etiquetas[0], etiquetas[-1]),
                                 key=f"rango_{etiquetas[0]}_{etiquetas[-1]}_{len(etiquetas)}")
    else:
        rango = (etiquetas[0], etiquetas[0])
    desde, hasta = periodos[etiquetas.index(rango[0])], periodos[etiquetas.index(rango[1])]
    datos_rango = datos if (desde, hasta) == (periodos[0], periodos[-1]) else analisis(entradas, desde, hasta)
    filas_rango = int((combinado["anio"] * 12 + combinado["mes"]).between(desde, hasta).sum())
    st.caption(f"Mostrando {filas_rango:,} filas del {eda.etiqueta(desde)} al {eda.etiqueta(hasta)}. "
               "Los indicadores superiores y el pronóstico usan todos los datos.")

    st.subheader("Cobertura temporal")
    st.caption("Filas por año y mes. Los espacios en blanco son meses sin datos.")
    cob = datos_rango["cobertura"]
    fig = px.imshow(cob.to_numpy(dtype=float), x=[str(m) for m in cob.columns], y=[str(a) for a in cob.index],
                    aspect="auto", color_continuous_scale="Blues", labels=dict(x="mes", y="año", color="filas"))
    st.plotly_chart(fig)

    st.subheader("Ventas mensuales")
    mc = datos_rango["mensual_completo"]
    izq, der = st.columns(2)
    for columna, col_ui in (("ventas_retail", izq), ("ventas_almacen", der)):
        with col_ui:
            st.plotly_chart(px.line(mc, x="fecha", y=columna, markers=True,
                                    title=columna, labels={columna: "cajas", "fecha": "mes"}))

    st.subheader("Ventas retail y transferencias a las tiendas")
    st.plotly_chart(px.line(mc, x="fecha", y=["ventas_retail", "transferencias_retail"], markers=True,
                            labels={"value": "cajas", "fecha": "mes", "variable": ""}))

    st.subheader("Por tipo de producto")
    tipo = datos_rango["tipo"]
    izq, der = st.columns(2)
    with izq:
        st.plotly_chart(px.bar(tipo, x="tipo_producto", y="ventas_retail", title="ventas_retail",
                               labels={"tipo_producto": "tipo", "ventas_retail": "cajas"}))
    with der:
        st.plotly_chart(px.bar(tipo, x="tipo_producto", y="ventas_almacen", title="ventas_almacen",
                               labels={"tipo_producto": "tipo", "ventas_almacen": "cajas"}))
    st.dataframe(tipo, hide_index=True)

    st.subheader("Principales proveedores")
    izq, der = st.columns(2)
    for clave, nombre, col_ui in (("prov_retail", "ventas_retail", izq), ("prov_almacen", "ventas_almacen", der)):
        top, concentracion, total = datos_rango[clave]
        with col_ui:
            st.caption(f"{nombre}: los 10 principales concentran {concentracion:.1f} % de {total:,} proveedores.")
            st.plotly_chart(px.bar(top, x="ventas", y="proveedor", orientation="h",
                                   labels={"ventas": "cajas", "proveedor": ""}).update_yaxes(autorange="reversed"))

    st.subheader("Créditos y ajustes (valores negativos)")
    st.dataframe(datos_rango["creditos"], hide_index=True)

with tab_pron:
    st.write("Suavizamiento exponencial de Holt-Winters (tendencia y estacionalidad anual), "
             "sobre el tramo de meses consecutivos más reciente.")
    columna = st.selectbox("Variable", ["ventas_retail", "ventas_almacen"])
    horizonte = st.slider("Meses a pronosticar", 3, 12, 6)

    tramo = eda.tramo_continuo(datos["mensual"])
    inicio = eda.etiqueta(tramo["anio"].iloc[0] * 12 + tramo["mes"].iloc[0])
    fin = eda.etiqueta(tramo["anio"].iloc[-1] * 12 + tramo["mes"].iloc[-1])
    if len(tramo) < eda.MESES_MINIMOS_PRONOSTICO:
        st.warning(f"Se necesitan al menos {eda.MESES_MINIMOS_PRONOSTICO} meses consecutivos. "
                   f"El tramo más reciente va de {inicio} a {fin} y tiene {len(tramo)}. "
                   "Sube también los archivos que cubran los meses que faltan.")
    else:
        try:
            serie, pron = eda.pronosticar(tramo, columna, horizonte)
        except ImportError:
            st.error("Falta la librería statsmodels. Instálala con: pip install statsmodels")
        else:
            st.caption(f"Tramo usado: {inicio} a {fin} ({len(tramo)} meses).")
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=serie.index, y=serie.values, mode="lines+markers", name="histórico"))
            fig.add_trace(go.Scatter(x=[serie.index[-1], *pron.index], y=[serie.values[-1], *pron.values],
                                     mode="lines+markers", name="pronóstico", line=dict(dash="dash")))
            fig.update_layout(title=f"{columna}: pronóstico a {horizonte} meses",
                              xaxis_title="mes", yaxis_title="cajas")
            st.plotly_chart(fig)
            st.dataframe(pd.DataFrame({"mes": pron.index.strftime("%Y-%m"), "cajas": pron.values.round(0)}),
                         hide_index=True)
            
with tab_seg:
    st.write("Agrupa los productos con K-Means según su comportamiento mensual: venta media, porcentaje de meses "
             "con venta, variabilidad (desviación entre media) y venta media de almacén. Los créditos y ajustes "
             "(valores negativos) se excluyen.")
    nombres_ok = [r["archivo"] for r in ok]
    por_defecto = [n for n in nombres_ok if "simulado" not in n.lower()] or nombres_ok
    seleccion = st.multiselect("Archivos a analizar", nombres_ok, default=por_defecto)
    minimo = st.slider("Meses mínimos con datos por producto", 3, 12, 6)

    if not seleccion:
        st.info("Elige al menos un archivo.")
    else:
        entradas_sel = tuple(e for e in entradas if e[0] in seleccion)
        try:
            productos = perfil(entradas_sel, minimo)
            tabla_k = curva(entradas_sel, minimo)
        except ValueError as e:
            st.error(str(e))
        else:
            mejor_k = int(tabla_k[tabla_k["k"] >= 3].sort_values("silhouette", ascending=False)["k"].iloc[0])
            st.caption(f"{len(productos):,} productos con al menos {minimo} meses de datos.")

            st.subheader("¿Cuántos segmentos?")
            izq, der = st.columns(2)
            with izq:
                st.plotly_chart(px.line(tabla_k, x="k", y="inercia", markers=True,
                                        title="Método del codo (inercia)"))
            with der:
                st.plotly_chart(px.line(tabla_k, x="k", y="silhouette", markers=True,
                                        title="Silhouette (más alto = grupos más separados)"))
            st.caption(f"Entre 3 y 8 segmentos, el mayor silhouette es con k = {mejor_k}. "
                       "Puedes cambiarlo si otro número te resulta más útil.")
            k = st.slider("Número de segmentos (k)", 2, 8, mejor_k)

            segmentados, resumen = segmentar(entradas_sel, minimo, k)
            st.subheader("Perfil de cada segmento")
            st.caption("El Segmento 1 es el de mayor venta media mensual (en cajas).")
            st.dataframe(resumen, hide_index=True)
            principal = resumen.iloc[0]
            st.info(f"El {principal['segmento']} reúne el {principal['% de productos']:.1f} % de los productos "
                    f"y el {principal['% de las ventas retail']:.1f} % de las ventas retail.")

            largo = resumen.melt(id_vars="segmento", value_vars=["% de productos", "% de las ventas retail"],
                                 var_name="medida", value_name="porcentaje")
            st.plotly_chart(px.bar(largo, x="segmento", y="porcentaje", color="medida", barmode="group",
                                   labels={"porcentaje": "%", "segmento": "", "medida": ""}))

            muestra = segmentados.sample(min(len(segmentados), 4000), random_state=42)
            st.plotly_chart(px.scatter(muestra, x="venta_media", y="meses_con_venta", color="segmento",
                                       log_x=True, hover_data=["descripcion", "proveedor"],
                                       labels={"venta_media": "venta media mensual (cajas)",
                                               "meses_con_venta": "% de meses con venta"}))

            st.subheader("Productos de cada segmento")
            segmento = st.selectbox("Segmento", sorted(segmentados["segmento"].unique()))
            columnas = ["descripcion", "proveedor", "tipo", "meses", "venta_media", "meses_con_venta",
                        "variabilidad", "almacen_medio"]
            st.dataframe(segmentados[segmentados["segmento"] == segmento][columnas].head(200).round(2),
                         hide_index=True)
            st.download_button("Descargar segmentación (CSV)",
                               segmentados.to_csv(index=False).encode("utf-8-sig"),
                               "segmentacion_productos.csv", "text/csv")