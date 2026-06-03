# RetailBI — Sistema de Gestión y Análisis de Datos Retail

> **Proyecto Universitario** — Módulo de autenticación + Panel ETL  
> Stack: **Next.js 16** · **Python FastAPI** · **Python Streamlit** · **PostgreSQL**

---

## 📁 Estructura del Proyecto

```
login/
├── frontend/                   # Next.js — Login, Registro, Dashboard
│   ├── app/
│   │   ├── api/auth/           # API Routes server-side
│   │   │   ├── login/          # POST /api/auth/login
│   │   │   ├── register/       # POST /api/auth/register
│   │   │   └── forgot-password/# POST /api/auth/forgot-password
│   │   ├── login/              # Página de inicio de sesión
│   │   ├── register/           # Página de registro
│   │   ├── forgot-password/    # Recuperación de contraseña
│   │   ├── dashboard/          # Panel principal (protegido con JWT)
│   │   ├── layout.tsx          # Layout raíz
│   │   └── globals.css         # Estilos globales + clases utilitarias
│   ├── components/
│   │   ├── LoginForm.tsx       # Formulario de login con validación inline
│   │   ├── RegisterForm.tsx    # Formulario de registro
│   │   └── ForgotPasswordForm.tsx
│   ├── lib/
│   │   ├── db.ts               # Pool de conexión PostgreSQL (pg)
│   │   └── auth.ts             # generateToken / verifyToken con jsonwebtoken
│   ├── .env.local              # Variables de entorno (NO subir a Git)
│   ├── .env.example            # Plantilla de variables
│   └── package.json
│
├── backend/                    # FastAPI — API REST de autenticación
│   ├── main.py                 # Endpoints + CORS + auditoría
│   ├── auth.py                 # bcrypt + JWT con python-jose
│   ├── database.py             # Engine SQLAlchemy desde variables de entorno
│   ├── models.py               # ORM: User + LoginAudit
│   ├── .env                    # Variables de entorno (NO subir a Git)
│   ├── .env.example            # Plantilla
│   └── requirements.txt
│
├── etl/                        # Streamlit — Panel ETL y análisis
│   ├── app.py                  # Dashboard con módulos: usuarios, auditoría, ETL
│   ├── .env                    # Variables de entorno (NO subir a Git)
│   ├── .env.example            # Plantilla
│   └── requirements.txt
│
├── init_db.sql                 # Script SQL inicial (ejecutar UNA SOLA VEZ)
└── README.md
```

---

## 🚀 Guía de Instalación Paso a Paso

### Requisitos previos

| Herramienta | Versión mínima |
|-------------|----------------|
| Node.js     | 18.x |
| Python      | 3.10.x |
| npm         | 9.x |

> La base de datos PostgreSQL está alojada en `pixan.com.gt:5544`.
> No es necesario instalarla localmente.

---

### Paso 1 — Inicializar la Base de Datos (solo una vez)

```bash
# Opción A: psql desde la terminal
psql -h pixan.com.gt -p 5544 -U umgAdmin -d retail_db -f init_db.sql

# Opción B: desde el panel Streamlit
# Inicia el ETL (Paso 4) y usa el módulo "⚙️ Ejecutar Migración"
```

**Usuarios de prueba creados:**

| Email | Contraseña | Rol |
|-------|-----------|-----|
| `admin@retail.com` | `admin123` | administrador |
| `analista@retail.com` | `admin123` | analista |

---

### Paso 2 — Frontend Next.js

```bash
cd frontend

# Instalar dependencias (pg, bcryptjs, jsonwebtoken ya están en package.json)
npm install

# Las variables de entorno ya están en .env.local
# Si necesitas regenerarlas:
# cp .env.example .env.local

# Iniciar servidor de desarrollo
npm run dev
```

✅ Disponible en **http://localhost:3000**

**Páginas:**

| Ruta | Descripción |
|------|-------------|
| `/` | Redirige a `/login` |
| `/login` | Inicio de sesión |
| `/register` | Registro de usuario |
| `/forgot-password` | Recuperación de contraseña |
| `/dashboard` | Panel BI (requiere JWT válido) |

---

### Paso 3 — Backend FastAPI (opcional)

> El frontend incluye API Routes propias. El backend FastAPI es opcional para
> arquitecturas con frontend y backend separados.

```bash
cd backend

# Crear entorno virtual
python -m venv venv

# Activar (Windows)
venv\Scripts\activate

# Activar (macOS/Linux)
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

# Las variables ya están en .env
# Verificar o crear: cp .env.example .env

# Iniciar servidor
uvicorn backend.main:app --reload --port 8000
```

✅ API en **http://localhost:8000** · Docs en **http://localhost:8000/docs**

**Endpoints:**

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/` | Estado de la API |
| `POST` | `/auth/login` | Login → JWT |
| `POST` | `/auth/register` | Registro |
| `POST` | `/auth/forgot-password` | Solicitud de recuperación |

---

### Paso 4 — Panel ETL Streamlit

```bash
cd etl

# Crear entorno virtual
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # macOS/Linux

# Instalar dependencias
pip install -r requirements.txt

# Variables de entorno ya configuradas en etl/.env
# Verificar: cp .env.example .env

# Iniciar el panel
streamlit run app.py
```

✅ Panel en **http://localhost:8501**

**Módulos del panel:**

| Módulo | Descripción |
|--------|-------------|
| 📋 Resumen | Métricas de usuarios y accesos del día |
| 👥 Usuarios | Tabla filtrable por rol |
| 🔍 Auditoría | Historial de intentos de login |
| 🛒 ETL Ventas | Consultas de análisis de ventas |
| ⚙️ Migración | Ejecutar `init_db.sql` desde la UI |

---

## 🔒 Seguridad

### Prevención de SQL Injection

Todas las consultas usan parámetros — **nunca concatenación de strings**:

```typescript
// ✅ CORRECTO (Next.js)
pool.query('SELECT * FROM users WHERE email = $1', [email])

// ❌ PROHIBIDO
pool.query(`SELECT * FROM users WHERE email = '${email}'`)
```

```python
# ✅ CORRECTO (Python)
pd.read_sql("SELECT * FROM ventas WHERE rol = %s", engine, params=('analista',))

# ❌ PROHIBIDO
pd.read_sql(f"SELECT * FROM ventas WHERE rol = '{rol}'", engine)
```

### Otras medidas

| Medida | Detalle |
|--------|---------|
| **bcrypt** | 12 rondas, contraseñas nunca en texto plano |
| **JWT HS256** | Firma + expiración de 8 horas |
| **Auditoría** | Todo intento (éxito/fallo) en `login_audit` |
| **Sanitización** | Email → `trim()` + `toLowerCase()` antes de cada query |
| **Mensajes genéricos** | Login/forgot-password no revelan si el email existe |
| **Anti-timing attack** | `bcrypt.compare()` siempre se ejecuta, aunque el usuario no exista |
| **Variables de entorno** | Credenciales en `.env` / `.env.local`, nunca en el código |

---

## 🗄️ Esquema de Base de Datos

```sql
CREATE TABLE users (
  id            SERIAL PRIMARY KEY,
  nombre        VARCHAR(100)  NOT NULL,
  email         VARCHAR(255)  UNIQUE NOT NULL,
  password_hash VARCHAR(255)  NOT NULL,
  rol           VARCHAR(50)   DEFAULT 'analista',
  activo        BOOLEAN       DEFAULT TRUE,
  created_at    TIMESTAMP     DEFAULT NOW()
);

CREATE TABLE login_audit (
  id              SERIAL PRIMARY KEY,
  email_intentado VARCHAR(255),
  ip_address      VARCHAR(50),
  exitoso         BOOLEAN      NOT NULL,
  fecha           TIMESTAMP    DEFAULT NOW()
);
```

---

## 🎨 Diseño Visual

| Variable CSS | Valor | Uso |
|-------------|-------|-----|
| `--bg-base` | `#0F172A` | Fondo de todas las páginas |
| `--bg-card` | `#1E293B` | Tarjetas y formularios |
| `--accent` | `#3B82F6` | Botones y elementos activos |
| `--text-primary` | `#F1F5F9` | Texto principal |
| `--text-muted` | `#94A3B8` | Labels y texto secundario |

---

## ❓ Solución de Problemas

**"Variable de entorno faltante: DB_HOST"**  
→ Verifica que `.env.local` (frontend) o `.env` (backend/etl) existan con los valores correctos.

**Error de conexión a PostgreSQL**  
```bash
psql -h pixan.com.gt -p 5544 -U umgAdmin -d retail_db -c "SELECT 1"
```
→ Si falla, verifica acceso de red al servidor.

**"ModuleNotFoundError: psycopg2"**  
```bash
pip install psycopg2-binary
```

**El dashboard redirige a /login con sesión activa**  
→ El JWT expiró (duración: 8h). Cierra sesión e inicia de nuevo.

**Estilos no se aplican en formularios**  
→ Verifica que `globals.css` contenga las clases `.input-style` y `.btn-primary`.

---

*RetailBI · Proyecto Universitario · Next.js + FastAPI + Streamlit + PostgreSQL*
