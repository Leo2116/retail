# backend/models.py
# Modelos Pydantic para validación de los datos de entrada de la API.

from pydantic import BaseModel, field_validator


class LoginRequest(BaseModel):
    """Datos requeridos para iniciar sesión."""
    email:    str  # Acepta nombre de usuario o correo (sin validación de formato)
    password: str

    @field_validator("email")
    @classmethod
    def usuario_no_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El usuario no puede estar vacío")
        return v

    @field_validator("password")
    @classmethod
    def password_no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("La contraseña no puede estar vacía")
        return v


class RegisterRequest(BaseModel):
    """Datos requeridos para registrar un nuevo usuario."""
    nombre:   str
    email:    str  # Campo de usuario — sin validación de formato email
    password: str
    rol:      str = "analista"

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El nombre no puede estar vacío")
        return v

    @field_validator("email")
    @classmethod
    def usuario_no_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El usuario no puede estar vacío")
        return v

    @field_validator("password")
    @classmethod
    def password_minimo(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres")
        return v

    @field_validator("rol")
    @classmethod
    def rol_valido(cls, v: str) -> str:
        roles_permitidos = {"administrador", "analista", "supervisor"}
        v = v.lower().strip()
        if v not in roles_permitidos:
            return "analista"
        return v


class ForgotPasswordRequest(BaseModel):
    """Datos requeridos para solicitar recuperación de contraseña."""
    email: str

    @field_validator("email")
    @classmethod
    def usuario_no_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El usuario no puede estar vacío")
        return v
