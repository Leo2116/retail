-- =============================================================
-- backend/init_db.sql
-- Script de inicialización de la base de datos RetailBI.
-- Ejecutar UNA SOLA VEZ antes de arrancar el servidor.
--
-- Comando:
--   psql -h pixan.com.gt -p 5544 -U umgAdmin -d umg_database -f backend/init_db.sql
-- =============================================================

-- ─── Tabla de usuarios ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    nombre        VARCHAR(100)  NOT NULL,
    email         VARCHAR(255)  UNIQUE NOT NULL,
    password_hash VARCHAR(255)  NOT NULL,
    rol           VARCHAR(50)   NOT NULL DEFAULT 'analista',
    activo        BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP     NOT NULL DEFAULT NOW()
);

-- ─── Tabla de auditoría de intentos de login ─────────────────────────────────
-- Registra TODOS los intentos (exitosos y fallidos) con IP y fecha
CREATE TABLE IF NOT EXISTS login_audit (
    id              SERIAL PRIMARY KEY,
    email_intentado VARCHAR(255),
    ip_address      VARCHAR(50),
    exitoso         BOOLEAN      NOT NULL,
    fecha           TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- ─── Índices de rendimiento ───────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_users_email   ON users (email);
CREATE INDEX IF NOT EXISTS idx_audit_email   ON login_audit (email_intentado);
CREATE INDEX IF NOT EXISTS idx_audit_fecha   ON login_audit (fecha DESC);

-- ─── Usuario administrador de prueba ─────────────────────────────────────────
-- Contraseña: admin123
-- Hash generado con: python -c "import bcrypt; print(bcrypt.hashpw(b'admin123', bcrypt.gensalt(12)).decode())"
INSERT INTO users (nombre, email, password_hash, rol)
VALUES (
    'Administrador',
    'admin@retail.com',
    '$2b$12$2SU.xHymthBf/jgDX/dOi.uHSPLSxnJkvZDF2uVQmPAy7Tq/4DpFK',
    'administrador'
)
ON CONFLICT (email) DO NOTHING;

-- Usuario analista de prueba
INSERT INTO users (nombre, email, password_hash, rol)
VALUES (
    'Ana Analista',
    'analista@retail.com',
    '$2b$12$2SU.xHymthBf/jgDX/dOi.uHSPLSxnJkvZDF2uVQmPAy7Tq/4DpFK',
    'analista'
)
ON CONFLICT (email) DO NOTHING;
