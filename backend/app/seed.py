"""Crea el esquema y carga cuentas y créditos ficticios de forma idempotente."""
import secrets
from pathlib import Path
import os
import sys
import time

import mysql.connector

from werkzeug.security import generate_password_hash

from .config import cargar_caso, parametros_db


def conectar(intentos: int = 30):
    for intento in range(1, intentos + 1):
        try:
            return mysql.connector.connect(**parametros_db(), autocommit=False)
        except mysql.connector.Error as error:
            print(f"[seed] Base de datos no disponible (intento {intento}): {error}", flush=True)
            time.sleep(2)
    raise SystemExit("[seed] No fue posible conectarse a la base de datos.")


def crear_cuenta(cursor, nombre: str, email: str, password: str, rol: str) -> bool:
    cursor.execute("SELECT id FROM cuentas WHERE email = %s", (email.lower(),))
    if cursor.fetchone():
        return False
    cursor.execute(
        "INSERT INTO cuentas (nombre, email, password_hash, rol, estado) VALUES (%s, %s, %s, %s, 'activo')",
        (nombre, email.lower(), generate_password_hash(password), rol),
    )
    return True


def inicializar_billetera(cursor, email):
    cursor.execute(
        "SELECT c.id FROM cuentas c LEFT JOIN billeteras b ON c.id=b.cuenta_id "
        "WHERE c.email=%s AND c.estado='activo' AND b.cuenta_id IS NULL", (email,),
    )
    cuenta = cursor.fetchone()
    if cuenta:
        cursor.execute("INSERT INTO billeteras (cuenta_id,codigo,saldo) VALUES (%s,%s,2000)",
                       (cuenta[0], secrets.token_hex(12)))
        cursor.execute("INSERT INTO movimientos (cuenta_id,importe,concepto) VALUES (%s,2000,'semilla')", cuenta)


def main() -> int:
    caso = cargar_caso()
    seed_password = os.environ.get("SEED_PASSWORD", "prueba123")

    conn = conectar()
    cursor = conn.cursor()
    try:
        directorio = Path(__file__).resolve().parents[2] / "database/init"
        archivos = ["01-esquema-base.sql"]
        if caso["clave"] == "marketplace":
            archivos.append("02-marketplace.sql")
        for archivo in archivos:
            esquema = (directorio / archivo).read_text(encoding="utf-8")
            cursor.execute(esquema)
            while cursor.nextset():
                pass

        creadas = 0
        creadas += crear_cuenta(
            cursor,
            "Administrador",
            os.environ.get("ADMIN_EMAIL", "admin@plantilla.test"),
            os.environ.get("ADMIN_PASSWORD", "admin123"),
            "admin",
        )
        for cuenta in caso.get("cuentas_prueba", []):
            creadas += crear_cuenta(cursor, cuenta["nombre"], cuenta["email"], seed_password, cuenta["rol"])

        if caso["clave"] == "marketplace":
            creadas += crear_cuenta(cursor, "Administración de prueba", "admin2@marketplace.test", seed_password, "admin")
            emails = [os.environ.get("ADMIN_EMAIL", "admin@plantilla.test").lower(), "admin2@marketplace.test"]
            emails.extend(cuenta["email"] for cuenta in caso["cuentas_prueba"])
            for email in dict.fromkeys(emails):
                inicializar_billetera(cursor, email)
            cursor.execute("SELECT id FROM cuentas WHERE estado='activo'")
            for (cuenta_id,) in cursor.fetchall():
                cursor.execute("SELECT cuenta_id FROM billeteras WHERE cuenta_id=%s", (cuenta_id,))
                if not cursor.fetchone():
                    cursor.execute("INSERT INTO billeteras (cuenta_id,codigo) VALUES (%s,%s)",
                                   (cuenta_id, secrets.token_hex(12)))

        conn.commit()
        print(f"[seed] Caso '{caso['clave']}': {creadas} cuenta(s) nueva(s).", flush=True)
        return 0
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
