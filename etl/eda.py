
import numpy as np
import pandas as pd

CANTIDADES = ["ventas_retail", "transferencias_retail", "ventas_almacen"]
MESES_MINIMOS_PRONOSTICO = 24    


def etiqueta(periodo):
    """24210 -> '2017-06'"""
    periodo = int(periodo)
    return f"{(periodo - 1) // 12}-{(periodo - 1) % 12 + 1:02d}"

def mensual(df):
    """Totales por mes: una fila por (anio, mes) con las tres cantidades y el número de filas."""
    g = df.groupby(["anio", "mes"])
    m = g[CANTIDADES].sum().join(g.size().rename("filas")).reset_index()
    m["fecha"] = pd.to_datetime(dict(year=m["anio"], month=m["mes"], day=1))
    return m.sort_values("fecha").reset_index(drop=True)


def mensual_completo(m):
    """Agrega los meses ausentes como vacíos, para que los gráficos no unan puntos separados por huecos."""
    rango = pd.date_range(m["fecha"].min(), m["fecha"].max(), freq="MS")
    columnas = CANTIDADES + ["filas"]
    return (m.set_index("fecha")[columnas].astype(float).reindex(rango)
             .rename_axis("fecha").reset_index())


def cobertura(df):
    """Filas por año (filas de la tabla) y mes (columnas). Un vacío significa que ese mes no existe."""
    c = df.groupby(["anio", "mes"]).size().unstack("mes").reindex(columns=range(1, 13))
    c.index = c.index.astype(int)
    c.columns = [int(x) for x in c.columns]
    return c


def por_tipo(df):
    t = df.groupby("tipo_producto")[["ventas_retail", "ventas_almacen"]].sum()
    t["filas"] = df.groupby("tipo_producto").size()
    for c in ["ventas_retail", "ventas_almacen"]:
        t[f"% {c}"] = (t[c].astype(float) / float(t[c].sum()) * 100).round(1)
    return t.sort_values("ventas_retail", ascending=False).reset_index()


def top_proveedores(df, n=10, col="ventas_retail"):
    """Devuelve (tabla de los n principales, % que concentran, cantidad total de proveedores)."""
    s = df.groupby("proveedor")[col].sum().astype(float).sort_values(ascending=False)
    top = s.head(n).rename("ventas").reset_index()
    total = float(s.sum())
    concentracion = float(s.head(n).sum() / total * 100) if total else 0.0
    return top, concentracion, int(len(s))


def creditos(df):
    """Peso de los valores negativos (créditos y ajustes) en cada cantidad."""
    filas = []
    for c in CANTIDADES:
        v = df[c].dropna().astype(float)
        neg, pos = v[v < 0], v[v > 0]
        filas.append({
            "columna": c, "valores negativos": int(len(neg)),
            "suma de negativos": float(neg.sum()), "suma de positivos": float(pos.sum()),
            "peso sobre los positivos (%)": float(abs(neg.sum()) / pos.sum() * 100) if pos.sum() else 0.0,
        })
    return pd.DataFrame(filas).round(2)

def tramo_continuo(m):
    """Meses consecutivos más recientes: el tramo sin huecos que termina en el último mes."""
    periodos = (m["anio"] * 12 + m["mes"]).astype(int).to_numpy()
    inicio = len(periodos) - 1
    while inicio > 0 and periodos[inicio] - periodos[inicio - 1] == 1:
        inicio -= 1
    return m.iloc[inicio:].reset_index(drop=True)


def pronosticar(tramo, col, horizonte):
    """Holt-Winters aditivo (tendencia y estacionalidad anual). Devuelve (serie, pronóstico)."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    serie = tramo.set_index("fecha")[col].astype(float)
    serie.index = pd.DatetimeIndex(serie.index, freq="MS")
    modelo = ExponentialSmoothing(serie, trend="add", seasonal="add", seasonal_periods=12).fit()
    return serie, modelo.forecast(horizonte)

def pares_consecutivos(df):
    """Una fila por producto y mes, con las ventas retail del mes siguiente como objetivo."""
    columnas = ["proveedor", "codigo_producto", "tipo_producto", "anio", "mes"] + CANTIDADES
    d = df[columnas].copy()
    d["periodo"] = (d["anio"] * 12 + d["mes"]).astype(int)
    base = (d.drop(columns=["anio", "mes"]).dropna()
             .drop_duplicates(subset=["proveedor", "codigo_producto", "periodo"]))
    objetivo = (base[["proveedor", "codigo_producto", "periodo", "ventas_retail"]]
                .assign(periodo=base["periodo"] - 1)
                .rename(columns={"ventas_retail": "ventas_siguiente"}))
    return base.merge(objetivo, on=["proveedor", "codigo_producto", "periodo"])


def evaluar_modelos(df, solo_retail=False, transiciones_prueba=3):
    """Compara el modelo ingenuo con una regresión lineal y dos gradient boosting.

    Separación por tiempo: las últimas `transiciones_prueba` transiciones mensuales son la prueba y
    todo lo anterior es entrenamiento. Los créditos (valores negativos) se excluyen.
    Devuelve (tabla de resultados, diccionario con información de la partición).
    """
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import LinearRegression

    datos = pares_consecutivos(df)
    periodos = sorted(datos["periodo"].unique())
    if len(periodos) <= transiciones_prueba:
        raise ValueError("No hay suficientes pares de meses consecutivos para separar entrenamiento y prueba.")
    corte = periodos[-transiciones_prueba]
    entrenamiento, prueba = datos[datos["periodo"] < corte], datos[datos["periodo"] >= corte]

    def sin_creditos(d):
        return d[(d["ventas_retail"] >= 0) & (d["ventas_siguiente"] >= 0)]

    train, test = sin_creditos(entrenamiento), sin_creditos(prueba)
    if len(train) < 100 or len(test) < 10:
        raise ValueError("Hay muy pocos pares de meses consecutivos para entrenar y evaluar.")

    numericas = ["ventas_retail"] if solo_retail else ["ventas_retail", "ventas_almacen", "transferencias_retail"]

    def matriz(d, columnas=None):
        X = d[numericas].astype(float).reset_index(drop=True)
        tipos = pd.get_dummies(d["tipo_producto"].astype(str), prefix="tipo", dtype=float).reset_index(drop=True)
        X = pd.concat([X, tipos], axis=1)
        return X if columnas is None else X.reindex(columns=columnas, fill_value=0.0)

    X_train = matriz(train)
    X_test = matriz(test, X_train.columns)
    y_train = train["ventas_siguiente"].astype(float).to_numpy()
    y_test = test["ventas_siguiente"].astype(float).to_numpy()
    lag = X_test["ventas_retail"].to_numpy()
    cero = lag == 0

    modelos = {
        "Ingenuo (mes anterior)": None,
        "Regresión lineal": LinearRegression,
        "Gradient boosting (error cuadrático)": lambda: HistGradientBoostingRegressor(random_state=42),
        "Gradient boosting (error absoluto)": lambda: HistGradientBoostingRegressor(
            loss="absolute_error", random_state=42),
    }
    filas = []
    for nombre, construir in modelos.items():
        pred = lag if construir is None else np.clip(construir().fit(X_train, y_train).predict(X_test), 0, None)
        error = np.abs(y_test - pred)
        filas.append({
            "modelo": nombre, "MAE": error.mean(),
            "WAPE %": error.sum() / np.abs(y_test).sum() * 100,
            "RMSE": float(np.sqrt(((y_test - pred) ** 2).mean())),
            "MAE si el mes actual es 0": error[cero].mean() if cero.any() else np.nan,
            "MAE si el mes actual es mayor que 0": error[~cero].mean() if (~cero).any() else np.nan,
        })
    resultados = pd.DataFrame(filas)
    mae_base = resultados.loc[0, "MAE"]
    resultados.insert(2, "vs. ingenuo (MAE %)", ((mae_base - resultados["MAE"]) / mae_base * 100))
    resultados = resultados.round(2)

    info = {
        "pares_entrenamiento": int(len(train)), "pares_prueba": int(len(test)),
        "creditos_excluidos": int(len(entrenamiento) - len(train) + len(prueba) - len(test)),
        "periodos_prueba": [etiqueta(p) for p in periodos[-transiciones_prueba:]],
        "venta_media_prueba": float(y_test.mean()),
    }

def perfil_productos(df, minimo_meses=6):
    """Una fila por producto con su comportamiento mensual de ventas retail."""

    d = df[["proveedor", "codigo_producto", "descripcion", "tipo_producto",
            "ventas_retail", "ventas_almacen"]].copy()

    d = d[d["ventas_retail"].notna() & (d["ventas_retail"] >= 0)]

    d["retail"] = d["ventas_retail"].astype(float)
    d["almacen"] = d["ventas_almacen"].astype(float).clip(lower=0).fillna(0.0)
    d["con_venta"] = (d["retail"] > 0).astype(float)

    p = d.groupby(["proveedor", "codigo_producto"]).agg(
        descripcion=("descripcion", "first"),
        tipo=("tipo_producto", "first"),
        meses=("retail", "size"),
        venta_media=("retail", "mean"),
        desviacion=("retail", "std"),
        meses_con_venta=("con_venta", "mean"),
        almacen_medio=("almacen", "mean"),
    ).reset_index()

    p["meses_con_venta"] = p["meses_con_venta"] * 100

    p["variabilidad"] = (
        p["desviacion"] / p["venta_media"]
    ).where(p["venta_media"] > 0, 0.0).fillna(0.0)

    p["total_retail"] = p["venta_media"] * p["meses"]

    return (
        p[p["meses"] >= minimo_meses]
        .drop(columns="desviacion")
        .reset_index(drop=True)
    )


def _matriz_segmentacion(p):
    """Variables estandarizadas para K-Means."""

    from sklearn.preprocessing import StandardScaler

    X = np.column_stack([
        np.log1p(p["venta_media"]),
        p["meses_con_venta"] / 100,
        np.log1p(p["variabilidad"].clip(upper=10)),
        np.log1p(p["almacen_medio"]),
    ])

    return StandardScaler().fit_transform(X)


def curva_k(p, k_max=8):
    """Calcula inercia y silhouette para distintos valores de k."""

    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    if len(p) < 50:
        raise ValueError(
            "Hay muy pocos productos con suficientes meses de datos para segmentar."
        )

    X = _matriz_segmentacion(p)
    filas = []

    for k in range(2, k_max + 1):
        modelo = KMeans(
            n_clusters=k,
            n_init=10,
            random_state=42
        ).fit(X)

        sil = silhouette_score(
            X,
            modelo.labels_,
            sample_size=min(len(X), 5000),
            random_state=42
        )

        filas.append({
            "k": k,
            "inercia": modelo.inertia_,
            "silhouette": sil
        })

    return pd.DataFrame(filas).round(3)


def segmentar_productos(p, k):
    """Aplica K-Means y genera el resumen de segmentos."""

    from sklearn.cluster import KMeans

    modelo = KMeans(
        n_clusters=k,
        n_init=10,
        random_state=42
    ).fit(_matriz_segmentacion(p))

    p = p.copy()
    p["cluster"] = modelo.labels_

    orden = (
        p.groupby("cluster")["venta_media"]
        .mean()
        .sort_values(ascending=False)
        .index
    )

    p["segmento"] = p["cluster"].map({
        c: f"Segmento {i + 1}"
        for i, c in enumerate(orden)
    })

    p = p.drop(columns="cluster").sort_values(
        ["segmento", "total_retail"],
        ascending=[True, False]
    )

    resumen = p.groupby("segmento").agg(
        productos=("segmento", "size"),
        venta_media=("venta_media", "mean"),
        meses_con_venta=("meses_con_venta", "mean"),
        variabilidad=("variabilidad", "mean"),
        almacen_medio=("almacen_medio", "mean"),
        ventas_totales=("total_retail", "sum"),
    ).reset_index()

    resumen["% de productos"] = (
        resumen["productos"] / resumen["productos"].sum() * 100
    )

    resumen["% de las ventas retail"] = (
        resumen["ventas_totales"] / resumen["ventas_totales"].sum() * 100
    )

    return (
        p.reset_index(drop=True),
        resumen.drop(columns="ventas_totales").round(2)
    )
