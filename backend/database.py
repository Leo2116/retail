# backend/database.py
# Configuración de la conexión a PostgreSQL con SQLAlchemy.
# Las credenciales se leen EXCLUSIVAMENTE desde variables de entorno del archivo .env.
# NUNCA escribir credenciales directamente en el código.

import os
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Cargar el archivo .env ubicado en la misma carpeta que este script
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# ─── Validación de variables requeridas ───────────────────────────────────────
_vars_requeridas = ["DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME"]
for _var in _vars_requeridas:
    if not os.environ.get(_var):
        raise EnvironmentError(
            f"Variable de entorno faltante: '{_var}'. "
            "Verifica que el archivo backend/.env esté configurado."
        )

# ─── Conexión con URL.create() — soporta caracteres especiales en la contraseña ─
# URL.create() escapa automáticamente "@", "#", "!" y otros caracteres.
# NO usar f-string aquí: f"...:{password}@..." rompe si la contraseña contiene "@".
connection_url = URL.create(
    drivername="postgresql+psycopg2",
    username=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],   # "@", "#", "!" quedan escapados internamente
    host=os.environ["DB_HOST"],
    port=int(os.environ["DB_PORT"]),
    database=os.environ["DB_NAME"],
)

# ─── Motor de SQLAlchemy ──────────────────────────────────────────────────────
# pool_pre_ping=True: verifica que la conexión esté activa antes de cada uso
engine = create_engine(connection_url, pool_pre_ping=True)

# ─── Sesión (disponible para uso futuro con ORM) ──────────────────────────────
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
