# 🔎 SalesLens

Plataforma para limpiar, consolidar y analizar ventas desde archivos CSV, JSON o XML. Sube uno o varios archivos desordenados y SalesLens devuelve una tabla limpia, un reporte de calidad, gráficos, un pronóstico de ventas y una segmentación de productos.

## Características

- Carga múltiple de archivos CSV, JSON y XML (detecta el separador del CSV).
- Mapeo automático de columnas al esquema estándar, sin importar los nombres originales.
- Limpieza y validación: números negativos entre paréntesis, separador de miles, textos y valores faltantes.
- Reporte de calidad por archivo: correcciones aplicadas, filas descartadas, avisos y columnas ignoradas.
- Deduplicación dentro y entre archivos.
- Exploración con filtro de fechas: cobertura temporal, ventas mensuales, tipo de producto, principales proveedores y créditos/ajustes.
- Pronóstico con suavizamiento exponencial Holt-Winters.
- Segmentación de productos con K-Means y curva de silhouette.
- Descarga de los datos limpios y de la segmentación en CSV.

## Requisitos

- Python 3.11 o superior
- Las dependencias de `requirements.txt`

## Instalación

```bash
# 1. Clonar el repositorio y entra a la carpeta
git clone <url-del-repositorio>
cd pymes_etl

# 2. Crear y activa un entorno virtual
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. Instalar las dependencias
pip install -r requirements.txt
```

## Ejecución

```bash
streamlit run app.py
```

La aplicación se abre en `http://localhost:8501`.

## Uso

1. Sube uno o varios archivos de ventas (`.csv`, `.json`, `.xml`).
2. Revisar la pestaña "Calidad del ETL" para ver que se corrigió o descartó.
3. Consultar los datos limpios y descargarlos en CSV.
4. En "Exploración" ajustar el rango de fechas para filtrar las gráficas.
5. En "Pronóstico" elegir la variable y los meses a pronosticar.
6. En ""Segmentación de productos" elegir los archivos, los meses mínimos y el número de segmentos.

## Estructura del proyecto

```
.
├── app.py                  # Interfaz Streamlit
├── etl/
│   ├── __init__.py
│   ├── lectores.py         # Lectura de CSV, JSON y XML
│   ├── mapeo.py            # Mapeo de columnas al esquema estándar
│   ├── limpieza.py         # Limpieza, validación y deduplicación
│   ├── pipeline.py         # Orquesta el ETL
│   └── eda.py              # Análisis, pronóstico y segmentación
├── .streamlit/
│   └── config.toml         # Tema visual (Night Owl)
├── requirements.txt
└── README.md
```

## Formato esperado de los datos

El ETL reconoce distintas variantes de encabezados y las normaliza a este esquema:

| Columna estándar | Ejemplo de encabezado original |
|---|---|
| `anio` | `YEAR`, `calendar_year` |
| `mes` | `MONTH`, `cal_month_num` |
| `proveedor` | `SUPPLIER`, `supplier` |
| `codigo_producto` | `ITEM CODE`, `item_code` |
| `descripcion` | `ITEM DESCRIPTION`, `item_description` |
| `tipo_producto` | `ITEM TYPE`, `item_type` |
| `ventas_retail` | `RETAIL SALES`, `rtl_sales` |
| `transferencias_retail` | `RETAIL TRANSFERS`, `rtl_transfers` |
| `ventas_almacen` | `WAREHOUSE SALES`, `whs_sales` |

## Tema

La interfaz usa un tema oscuro con azul `#82AAFF` sobre fondo `#011627`. La configuración vive en `.streamlit/config.toml` y el estilo de las gráficas de Plotly se define en `app.py`.

## Datos

La carpeta `datos_muestra/` (datos de ejemplo) y los archivos generados están excluidos de Git mediante `.gitignore`.
