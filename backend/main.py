# backend/main.py — RetailBI API v4
# ✅ Consultas SQL parametrizadas — NUNCA concatenar variables de usuario
# ✅ Nombres de tabla vienen del inspector (lista blanca), no del input

from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
import io

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import inspect as sa_inspect, text

from .auth import create_token, decode_token, hash_password, verify_password
from .database import engine
from .models import LoginRequest, RegisterRequest

_DUMMY_HASH = "$2b$12$KIXg/WqWnNs4fJP4ADwmXOf7GMAmV6wDNrlnPOPF.LzG6FW5.zb1m"


def _tabla_existe(tabla: str) -> bool:
    try:
        return tabla in sa_inspect(engine).get_table_names()
    except Exception:
        return False


# ── Verificación JWT ──────────────────────────────────────────────────────────
_bearer = HTTPBearer(auto_error=False)

def _verificar_token(creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> dict:
    if not creds:
        raise HTTPException(status_code=401, detail="Token de autenticación requerido")
    payload = decode_token(creds.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    return payload

def _solo_admin(payload: dict = Depends(_verificar_token)) -> dict:
    if payload.get("rol") != "administrador":
        raise HTTPException(status_code=403, detail="Acceso restringido a administradores")
    return payload


# ── Startup: crear tablas y usuarios de prueba ────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    with engine.begin() as conn:
        # Tablas del sistema
        conn.execute(text("""CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL, password_hash VARCHAR(255) NOT NULL,
            rol VARCHAR(50) NOT NULL DEFAULT 'analista',
            activo BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP NOT NULL DEFAULT NOW())"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS login_audit (
            id SERIAL PRIMARY KEY, email_intentado VARCHAR(255),
            ip_address VARCHAR(50), exitoso BOOLEAN NOT NULL,
            fecha TIMESTAMP NOT NULL DEFAULT NOW())"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS etl_historial (
            id SERIAL PRIMARY KEY, archivo VARCHAR(255), usuario VARCHAR(100),
            fecha TIMESTAMP DEFAULT NOW(),
            registros_procesados INTEGER DEFAULT 0,
            registros_rechazados INTEGER DEFAULT 0,
            estado VARCHAR(50) DEFAULT 'completado')"""))

        # Migrar etl_historial si tenía columnas viejas
        for col, tipo in [("registros_procesados", "INTEGER DEFAULT 0"),
                          ("estado", "VARCHAR(50) DEFAULT 'completado'")]:
            try:
                conn.execute(text(f"ALTER TABLE etl_historial ADD COLUMN IF NOT EXISTS {col} {tipo}"))
            except Exception:
                pass

        # Tablas de negocio (crea solo si no existen — respeta datos existentes)
        conn.execute(text("""CREATE TABLE IF NOT EXISTS sucursales (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            ciudad VARCHAR(100), region VARCHAR(100), activa BOOLEAN DEFAULT TRUE)"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS promociones (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            descuento DECIMAL(5,2), fecha_inicio DATE, fecha_fin DATE)"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS clientes (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            email VARCHAR(255), telefono VARCHAR(20), region VARCHAR(100))"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS empleados (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            cargo VARCHAR(100), sucursal_id INTEGER)"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS productos (
            id SERIAL PRIMARY KEY, nombre VARCHAR(100) NOT NULL,
            categoria VARCHAR(100), precio DECIMAL(10,2), stock INTEGER DEFAULT 0)"""))

        conn.execute(text("""CREATE TABLE IF NOT EXISTS ventas (
            id SERIAL PRIMARY KEY, fecha DATE,
            cliente_id INTEGER, producto_id INTEGER,
            empleado_id INTEGER, sucursal_id INTEGER, promocion_id INTEGER,
            cantidad INTEGER DEFAULT 1, total DECIMAL(10,2))"""))

        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_email ON users (email)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_audit_fecha ON login_audit (fecha DESC)"))

        # Insertar usuarios de prueba si no existen (verifica por email, no por COUNT)
        for nombre, email, pwd, rol in [
            ("Administrador", "admin@retail.com",    "admin123",    "administrador"),
            ("Analista",      "analista@retail.com", "analista123", "analista"),
        ]:
            ya_existe = conn.execute(
                text("SELECT id FROM users WHERE email = :e"), {"e": email}
            ).fetchone()
            if not ya_existe:
                conn.execute(
                    text("INSERT INTO users (nombre, email, password_hash, rol) VALUES (:n,:e,:h,:r)"),
                    {"n": nombre, "e": email, "h": hash_password(pwd), "r": rol},
                )
    yield


app = FastAPI(title="RetailBI — API", version="4.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _auditoria(email: str, ip: str, exitoso: bool) -> None:
    try:
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO login_audit (email_intentado, ip_address, exitoso) VALUES (:e,:i,:x)"),
                {"e": email, "i": ip, "x": exitoso},
            )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
# AUTH
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/")
def health():
    return {"status": "ok", "mensaje": "RetailBI API v4 funcionando correctamente"}


@app.post("/auth/login")
def login(data: LoginRequest, request: Request):
    ip    = request.client.host if request.client else "desconocida"
    email = data.email.strip().lower()

    with engine.connect() as conn:
        u = conn.execute(
            text("SELECT id, nombre, email, password_hash, rol, activo FROM users WHERE email = :e"),
            {"e": email},
        ).fetchone()

    valida  = verify_password(data.password, u.password_hash if u else _DUMMY_HASH)
    exitoso = bool(u) and valida and bool(u.activo)
    _auditoria(email, ip, exitoso)

    if not exitoso:
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    token = create_token({"sub": u.email, "nombre": u.nombre, "rol": u.rol})
    return {
        "token":   token,
        "usuario": {"nombre": u.nombre, "email": u.email, "rol": u.rol},
    }


@app.post("/auth/register", status_code=201)
def register(data: RegisterRequest):
    email = data.email.strip().lower()
    with engine.connect() as conn:
        if conn.execute(text("SELECT id FROM users WHERE email = :e"), {"e": email}).fetchone():
            raise HTTPException(status_code=409, detail="El correo ya está registrado")
    with engine.begin() as conn:
        row = conn.execute(
            text("INSERT INTO users (nombre, email, password_hash, rol) VALUES (:n,:e,:h,:r) RETURNING id, nombre, email, rol"),
            {"n": data.nombre.strip(), "e": email, "h": hash_password(data.password), "r": data.rol},
        ).fetchone()
    return {"mensaje": "Usuario registrado", "id": row.id, "nombre": row.nombre, "email": row.email, "rol": row.rol}


# ══════════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/dashboard/stats")
def stats(_token: dict = Depends(_verificar_token)) -> Dict[str, Any]:
    res = {"total_clientes": 0, "total_empleados": 0, "total_productos": 0,
           "total_ventas": 0, "ingresos_totales": 0.0, "ticket_promedio": 0.0}
    with engine.connect() as conn:
        for tabla, campo in [("clientes","total_clientes"), ("empleados","total_empleados"),
                              ("productos","total_productos")]:
            if _tabla_existe(tabla):
                res[campo] = int(conn.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar() or 0)
        if _tabla_existe("ventas"):
            r = conn.execute(text(
                "SELECT COUNT(*), COALESCE(SUM(total),0), COALESCE(AVG(total),0) FROM ventas"
            )).fetchone()
            if r:
                res["total_ventas"]     = int(r[0])
                res["ingresos_totales"] = float(r[1])
                res["ticket_promedio"]  = round(float(r[2]), 2)
    return res


@app.get("/dashboard/ventas-por-sucursal")
def ventas_por_sucursal(_token: dict = Depends(_verificar_token)) -> List[Dict[str, Any]]:
    if not _tabla_existe("ventas") or not _tabla_existe("sucursales"):
        return []
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT s.nombre, COALESCE(SUM(v.total),0) AS ingresos, COUNT(v.id_venta) AS transacciones
            FROM ventas v JOIN sucursales s ON v.id_sucursal = s.id_sucursal
            GROUP BY s.nombre ORDER BY ingresos DESC
        """)).fetchall()
    return [{"nombre": r[0], "ingresos": float(r[1]), "transacciones": int(r[2])} for r in rows]


@app.get("/dashboard/top-productos")
def top_productos(_token: dict = Depends(_verificar_token)) -> List[Dict[str, Any]]:
    if not _tabla_existe("ventas") or not _tabla_existe("productos"):
        return []
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT p.nombre, p.categoria, COALESCE(SUM(v.cantidad),0) AS unidades, COALESCE(SUM(v.total),0) AS ingresos
            FROM ventas v JOIN productos p ON v.id_producto = p.id_producto
            GROUP BY p.nombre, p.categoria ORDER BY ingresos DESC LIMIT 5
        """)).fetchall()
    return [{"nombre": r[0], "categoria": r[1] or "", "unidades": int(r[2]), "ingresos": float(r[3])} for r in rows]


@app.get("/dashboard/ventas-por-region")
def ventas_por_region(_token: dict = Depends(_verificar_token)) -> List[Dict[str, Any]]:
    if not _tabla_existe("ventas") or not _tabla_existe("clientes"):
        return []
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT c.region, COALESCE(SUM(v.total),0) AS ingresos, COUNT(v.id_venta) AS ventas
            FROM ventas v JOIN clientes c ON v.id_cliente = c.id_cliente
            WHERE c.region IS NOT NULL
            GROUP BY c.region ORDER BY ingresos DESC
        """)).fetchall()
    return [{"region": r[0], "ingresos": float(r[1]), "ventas": int(r[2])} for r in rows]


@app.get("/dashboard/historial-cargas")
def historial_cargas(_token: dict = Depends(_verificar_token)) -> List[Dict[str, Any]]:
    if not _tabla_existe("etl_historial"):
        return []
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, archivo, usuario, fecha, registros_procesados, registros_rechazados, estado "
            "FROM etl_historial ORDER BY fecha DESC LIMIT 20"
        )).fetchall()
    return [{
        "id": r[0], "archivo": r[1] or "", "usuario": r[2] or "",
        "fecha": r[3].isoformat() if r[3] else "",
        "registros_procesados": int(r[4] or 0),
        "registros_rechazados": int(r[5] or 0),
        "estado": r[6] or "completado",
    } for r in rows]


@app.get("/auditoria/accesos")
def auditoria_accesos(_token: dict = Depends(_solo_admin)) -> List[Dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, email_intentado, ip_address, exitoso, fecha "
            "FROM login_audit ORDER BY fecha DESC LIMIT 50"
        )).fetchall()
    return [{
        "id": r[0], "email": r[1] or "", "ip": r[2] or "",
        "exitoso": bool(r[3]), "fecha": r[4].isoformat() if r[4] else "",
    } for r in rows]


# ══════════════════════════════════════════════════════════════════════════════
# UPLOAD (usado por el frontend directamente)
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/dashboard/upload")
async def upload(archivo: UploadFile = File(...), token_data: dict = Depends(_verificar_token)):
    try:
        import pandas as pd
    except ImportError:
        raise HTTPException(status_code=500, detail="pandas no instalado")

    nombre = archivo.filename or "sin_nombre"
    if not any(nombre.lower().endswith(e) for e in (".csv", ".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Solo se aceptan .csv, .xlsx, .xls")

    contenido = await archivo.read()
    try:
        df = pd.read_csv(io.BytesIO(contenido)) if nombre.lower().endswith(".csv") else pd.read_excel(io.BytesIO(contenido))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error al leer el archivo: {e}")

    total     = len(df)
    df        = df.dropna(how="all").drop_duplicates()
    procesados = len(df)
    rechazados = total - procesados
    usuario    = token_data.get("nombre") or token_data.get("sub") or "desconocido"

    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO etl_historial (archivo, usuario, registros_procesados, registros_rechazados, estado) "
                 "VALUES (:a,:u,:p,:r,:e)"),
            {"a": nombre, "u": usuario, "p": procesados, "r": rechazados, "e": "completado"},
        )

    return {"exitoso": True, "archivo": nombre,
            "registros_procesados": procesados, "registros_rechazados": rechazados}
