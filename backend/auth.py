# backend/auth.py
# Utilidades de autenticación: hashing de contraseñas (bcrypt) y JWT (PyJWT).
# El secreto JWT se lee siempre desde os.environ — NUNCA hardcodeado.

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# ─── Configuración JWT ────────────────────────────────────────────────────────
JWT_SECRET           = os.environ["JWT_SECRET"]   # Falla explícitamente si no existe
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "8"))
ALGORITHM            = "HS256"


def hash_password(plain_password: str) -> str:
    """
    Genera un hash bcrypt de la contraseña.
    12 rondas de salt: balance seguro entre velocidad y seguridad.
    Retorna el hash como string UTF-8.
    """
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Compara una contraseña en texto plano con su hash bcrypt.
    Retorna True si coinciden, False si no.
    Nunca lanza excepción — siempre retorna booleano.
    """
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def create_token(data: dict) -> str:
    """
    Crea y firma un token JWT con el payload proporcionado.
    Agrega automáticamente el campo 'exp' con la expiración.
    """
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """
    Verifica y decodifica un token JWT.
    Retorna el payload si es válido, None si expiró o está malformado.
    """
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
