CREATE TABLE IF NOT EXISTS billeteras (
    cuenta_id BIGINT UNSIGNED PRIMARY KEY,
    saldo BIGINT NOT NULL DEFAULT 0 CHECK (saldo >= 0),
    codigo VARCHAR(32) NOT NULL UNIQUE,
    huella CHAR(64) UNIQUE,
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS referidos (
    invitado_id BIGINT UNSIGNED PRIMARY KEY,
    referidor_id BIGINT UNSIGNED NOT NULL,
    FOREIGN KEY (invitado_id) REFERENCES cuentas(id),
    FOREIGN KEY (referidor_id) REFERENCES cuentas(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS agentes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    autor_id BIGINT UNSIGNED NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    descripcion TEXT NOT NULL,
    precio BIGINT NOT NULL CHECK (precio > 0),
    categoria VARCHAR(100) NOT NULL,
    endpoint VARCHAR(500) NOT NULL,
    modelo VARCHAR(160) NOT NULL,
    estado ENUM('pendiente', 'aprobado', 'rechazado') NOT NULL DEFAULT 'pendiente',
    FOREIGN KEY (autor_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS programaciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    agente_id BIGINT UNSIGNED NOT NULL,
    prompt TEXT NOT NULL,
    intervalo INT,
    umbral BIGINT,
    proxima DATETIME(6) NOT NULL,
    armada BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX ix_programaciones_proxima (proxima, id),
    INDEX ix_programaciones_cuenta (cuenta_id, armada),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (agente_id) REFERENCES agentes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ejecuciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    agente_id BIGINT UNSIGNED NOT NULL,
    agente_nombre VARCHAR(120) NOT NULL,
    programacion_id BIGINT UNSIGNED,
    clave_reintento VARBINARY(128),
    solicitud CHAR(64),
    costo BIGINT NOT NULL,
    resultado TEXT NOT NULL,
    fecha DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    UNIQUE (cuenta_id, clave_reintento),
    INDEX ix_ejecuciones_cuenta (cuenta_id, id),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (agente_id) REFERENCES agentes(id),
    FOREIGN KEY (programacion_id) REFERENCES programaciones(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS movimientos (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    cuenta_id BIGINT UNSIGNED NOT NULL,
    importe BIGINT NOT NULL,
    concepto ENUM('semilla', 'referido', 'ejecucion', 'transferencia') NOT NULL,
    otra_cuenta_id BIGINT UNSIGNED,
    ejecucion_id BIGINT UNSIGNED,
    fecha DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX ix_movimientos_cuenta (cuenta_id, id),
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (otra_cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (ejecucion_id) REFERENCES ejecuciones(id)
) ENGINE=InnoDB;
