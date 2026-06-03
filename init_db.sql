-- =============================================================
-- init_db.sql — Script de inicialización de base de datos
-- Sistema RetailBI — Universidad
-- Ejecutar UNA SOLA VEZ para preparar el esquema inicial
-- =============================================================

-- ─────────────────────────────────────────────────────────────
-- TABLA: users
-- Almacena las credenciales y datos de los usuarios del sistema
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
  id           SERIAL PRIMARY KEY,
  nombre       VARCHAR(100)  NOT NULL,
  email        VARCHAR(255)  UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  rol          VARCHAR(50)   NOT NULL DEFAULT 'analista',
  activo       BOOLEAN       NOT NULL DEFAULT TRUE,
  created_at   TIMESTAMP     NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────────────────────
-- TABLA: login_audit
-- Registra todos los intentos de inicio de sesión (exitosos
-- y fallidos) para trazabilidad y seguridad
-- ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS login_audit (
  id              SERIAL PRIMARY KEY,
  email_intentado VARCHAR(255),
  ip_address      VARCHAR(50),
  exitoso         BOOLEAN      NOT NULL,
  fecha           TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────────────────────
-- USUARIO ADMINISTRADOR DE PRUEBA
-- Contraseña: admin123
-- Hash generado con bcrypt (saltRounds: 12)
-- Para generar uno nuevo: python -c "import bcrypt; print(bcrypt.hashpw(b'admin123', bcrypt.gensalt(12)).decode())"
-- ─────────────────────────────────────────────────────────────
INSERT INTO users (nombre, email, password_hash, rol)
VALUES (
  'Administrador',
  'admin@retail.com',
  '$2b$12$2SU.xHymthBf/jgDX/dOi.uHSPLSxnJkvZDF2uVQmPAy7Tq/4DpFK',
  'administrador'
)
ON CONFLICT (email) DO NOTHING;

-- Usuario analista de prueba (contraseña: analista123)
INSERT INTO users (nombre, email, password_hash, rol)
VALUES (
  'Ana López',
  'analista@retail.com',
  '$2b$12$2SU.xHymthBf/jgDX/dOi.uHSPLSxnJkvZDF2uVQmPAy7Tq/4DpFK',
  'analista'
)
ON CONFLICT (email) DO NOTHING;

-- ─────────────────────────────────────────────────────────────
-- ÍNDICES para mejorar el rendimiento de las consultas frecuentes
-- ─────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_users_email      ON users (email);
CREATE INDEX IF NOT EXISTS idx_audit_email      ON login_audit (email_intentado);
CREATE INDEX IF NOT EXISTS idx_audit_fecha      ON login_audit (fecha DESC);
