# etl/app.py — RetailBI ETL API (FastAPI)
# Ejecutar con: uvicorn app:app --reload --port 8001
#
# ✅ SQL injection: valores como parámetros, nunca interpolados
# ✅ Nombres de tabla validados contra lista blanca antes de usarlos en SQL

import io
import os
from typing import Any, Dict, List, Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, inspect as sa_inspect, text
from sqlalchemy.engine import URL

# ── Variables de entorno ──────────────────────────────────────────────────────
_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_DIR, ".env"))
load_dotenv(os.path.join(_DIR, "..", ".env"))

# ── Conexión a PostgreSQL ─────────────────────────────────────────────────────
_vars = ["DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME"]
for _v in _vars:
    if not os.environ.get(_v):
        raise EnvironmentError(f"Variable de entorno faltante: {_v}")

engine = create_engine(
    URL.create(
        drivername="postgresql+psycopg2",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
    ),
    pool_pre_ping=True,
)

# ── Lista blanca de tablas (previene inyección via nombre de tabla) ───────────
TABLAS_PERMITIDAS = {
    "clientes", "empleados", "productos", "ventas",
    "sucursales", "promociones", "etl_historial",
}

# ── Mapeo de columnas para detección automática de tabla destino ─────────────
_MAPA_TABLA = {
    "ventas":      {"fecha", "cliente_id", "producto_id", "total", "cantidad"},
    "clientes":    {"nombre", "email", "telefono", "region"},
    "productos":   {"nombre", "categoria", "precio", "stock"},
    "empleados":   {"nombre", "cargo", "sucursal_id"},
    "sucursales":  {"nombre", "ciudad"},
    "promociones": {"nombre", "descuento", "fecha_inicio"},
}


def _detectar_tabla(columnas: List[str]) -> Optional[str]:
    """Detecta la tabla destino basándose en la coincidencia de columnas."""
    cols = {c.lower() for c in columnas}
    mejor = (0, None)
    for tabla, esperadas in _MAPA_TABLA.items():
        overlap = len(cols & esperadas)
        if overlap > mejor[0]:
            mejor = (overlap, tabla)
    return mejor[1] if mejor[0] >= 2 else None


def _tablas_reales() -> List[str]:
    try:
        return sa_inspect(engine).get_table_names()
    except Exception:
        return []


# ── Aplicación FastAPI ────────────────────────────────────────────────────────
app = FastAPI(
    title="RetailBI — ETL API",
    description="Procesamiento y carga de archivos CSV/Excel hacia PostgreSQL",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health():
    return {"status": "ok", "mensaje": "RetailBI ETL API v2 funcionando en puerto 8001"}


# ── GET /etl/tablas ───────────────────────────────────────────────────────────
@app.get("/etl/tablas")
def listar_tablas() -> List[Dict[str, Any]]:
    """Retorna todas las tablas de la BD con su conteo de registros."""
    tablas = _tablas_reales()
    resultado = []
    with engine.connect() as conn:
        for tabla in tablas:
            # tabla viene del inspector (lista blanca real) — seguro interpolar
            try:
                n = conn.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar() or 0
            except Exception:
                n = 0
            resultado.append({"tabla": tabla, "registros": int(n)})
    return resultado


# ── GET /etl/preview/{tabla} ──────────────────────────────────────────────────
@app.get("/etl/preview/{tabla}")
def preview_tabla(tabla: str) -> List[Dict[str, Any]]:
    """Retorna los primeros 100 registros de la tabla indicada."""
    tablas_validas = set(_tablas_reales())
    if tabla not in tablas_validas:
        raise HTTPException(status_code=404, detail=f"Tabla '{tabla}' no encontrada en la base de datos")

    # tabla validada contra la BD — seguro interpolar
    with engine.connect() as conn:
        rows = conn.execute(text(f"SELECT * FROM {tabla} LIMIT 100")).mappings().fetchall()
    return [dict(r) for r in rows]


# ── POST /etl/cargar-csv ──────────────────────────────────────────────────────
@app.post("/etl/cargar-csv")
async def cargar_csv(
    archivo: UploadFile = File(...),
) -> Dict[str, Any]:
    """
    Procesa un archivo CSV o Excel:
    - Elimina filas completamente nulas y duplicadas
    - Convierte valores negativos en positivos (precio, stock, cantidad, total)
    - Detecta automáticamente la tabla destino por las columnas
    - Inserta en PostgreSQL y registra en etl_historial
    """
    nombre = archivo.filename or "sin_nombre"
    if not any(nombre.lower().endswith(e) for e in (".csv", ".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Solo se aceptan archivos .csv, .xlsx o .xls")

    contenido = await archivo.read()
    errores: List[str] = []

    # ── Leer archivo ──────────────────────────────────────────────────────────
    try:
        if nombre.lower().endswith(".csv"):
            df = pd.read_csv(io.BytesIO(contenido))
        else:
            df = pd.read_excel(io.BytesIO(contenido))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al leer el archivo: {e}")

    total_original = len(df)

    # ── Limpieza básica ───────────────────────────────────────────────────────
    df = df.dropna(how="all").drop_duplicates()
    registros_rechazados = total_original - len(df)
    if registros_rechazados:
        errores.append(f"{registros_rechazados} filas eliminadas (nulas o duplicadas)")

    # Convertir columnas numéricas negativas a positivas
    for col in df.columns:
        if col.lower() in {"precio", "stock", "cantidad", "total", "monto", "valor"}:
            if pd.api.types.is_numeric_dtype(df[col]):
                negativos = int((df[col] < 0).sum())
                if negativos:
                    df[col] = df[col].abs()
                    errores.append(f"{negativos} valores negativos corregidos en columna '{col}'")

    registros_procesados = len(df)

    # ── Detectar tabla destino ────────────────────────────────────────────────
    tabla_destino = _detectar_tabla(df.columns.tolist())
    tablas_reales = set(_tablas_reales())

    if not tabla_destino or tabla_destino not in tablas_reales:
        tabla_destino = "etl_historial_datos"
        errores.append(f"No se detectó tabla automáticamente. Verifica las columnas del archivo.")

    # ── Insertar en PostgreSQL ────────────────────────────────────────────────
    estado = "completado"
    try:
        df.to_sql(tabla_destino, con=engine, if_exists="append", index=False)
    except Exception as e:
        estado = "error"
        errores.append(f"Error al insertar en '{tabla_destino}': {e}")
        registros_procesados = 0
        registros_rechazados = total_original

    # ── Registrar en etl_historial ────────────────────────────────────────────
    try:
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO etl_historial (archivo, usuario, registros_procesados, registros_rechazados, estado) "
                     "VALUES (:a, :u, :p, :r, :e)"),
                {"a": nombre, "u": "etl-api", "p": registros_procesados, "r": registros_rechazados, "e": estado},
            )
    except Exception as e:
        errores.append(f"No se pudo registrar en historial: {e}")

    return {
        "exitoso":              estado == "completado",
        "archivo":              nombre,
        "tabla_destino":        tabla_destino,
        "registros_procesados": registros_procesados,
        "registros_rechazados": registros_rechazados,
        "errores":              errores,
    }
