"""Registro, inicio y cierre de sesión."""
import hashlib
import hmac

from flask import Blueprint, abort, current_app, jsonify, request, session
from mysql.connector.errors import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from . import correo
from .db import confirmar, consultar, ejecutar
from .marketplace import perfil_completo
from .seguridad import login_requerido, usuario_actual

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _datos():
    datos = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(datos, dict):
        abort(400, "Datos de cuenta inválidos.")
    return datos


def _campo(datos, campo):
    valor = datos.get(campo, "")
    if not isinstance(valor, str):
        abort(400, f"Campo inválido: {campo}.")
    return valor


@bp.post("/registro")
def registro():
    datos = _datos()
    nombre = _campo(datos, "nombre").strip()
    email = _campo(datos, "email").strip().lower()
    password = _campo(datos, "password")
    rol = _campo(datos, "rol")
    codigo = _campo(datos, "referido").strip()

    if len(nombre) > 120 or len(email) > 254 or not perfil_completo(nombre, email):
        abort(400, "Indique un nombre y correo válidos.")
    if not 6 <= len(password) <= 256:
        abort(400, "La contraseña debe tener entre 6 y 256 caracteres.")

    caso = current_app.config["CASO"]
    configuracion = caso["roles"].get(rol, {})
    if not configuracion.get("registro_publico"):
        abort(400, "Tipo de cuenta inválido.")
    referidor = None
    if codigo:
        if caso["clave"] != "marketplace" or len(codigo) != 24:
            abort(400, "Código de referido inválido.")
        referidor = consultar(
            "SELECT b.cuenta_id FROM billeteras b JOIN cuentas c ON c.id=b.cuenta_id "
            "WHERE b.codigo=%s AND c.estado='activo'", (codigo,), uno=True,
        )
        if not referidor:
            abort(400, "Código de referido inválido.")

    estado = "pendiente" if configuracion["requiere_aprobacion"] else "activo"
    try:
        cuenta_id = ejecutar(
            "INSERT INTO cuentas (nombre,email,password_hash,rol,estado) VALUES (%s,%s,%s,%s,%s)",
            (nombre, email, generate_password_hash(password), rol, estado),
        )
    except IntegrityError as error:
        if error.errno != 1062:
            raise
        abort(409, "El correo ya está registrado.")
    if referidor:
        ejecutar("INSERT INTO referidos (invitado_id,referidor_id) VALUES (%s,%s)", (cuenta_id, referidor["cuenta_id"]))
    confirmar()
    texto = (
        "Su cuenta fue creada y quedó pendiente de aprobación."
        if estado == "pendiente" else "Su cuenta fue creada y ya puede iniciar sesión."
    )
    correo.enviar(email, "Registro recibido", f"Hola {nombre}. {texto}")
    return jsonify(mensaje=texto), 201


@bp.post("/ingresar")
def ingresar():
    datos = _datos()
    email = _campo(datos, "email").strip().lower()
    password = _campo(datos, "password")
    if len(email) > 254 or len(password) > 256:
        abort(401, "Correo o contraseña incorrectos.")
    cuenta = consultar(
        "SELECT id,nombre,email,rol,estado,password_hash FROM cuentas WHERE email=%s", (email,), uno=True,
    )
    if not cuenta:
        abort(401, "Correo o contraseña incorrectos.")
    guardado = cuenta.pop("password_hash")
    anterior = len(guardado) == 32
    # Las cuentas existentes de la plantilla se actualizan al iniciar sesión.
    valida = (
        hmac.compare_digest(guardado, hashlib.md5(password.encode()).hexdigest())
        if anterior else check_password_hash(guardado, password)
    )
    if not valida:
        abort(401, "Correo o contraseña incorrectos.")
    if cuenta["estado"] != "activo":
        abort(403, f"La cuenta está en estado '{cuenta['estado']}'.")
    if anterior:
        ejecutar("UPDATE cuentas SET password_hash=%s WHERE id=%s AND password_hash=%s",
                 (generate_password_hash(password), cuenta["id"], guardado))
        confirmar()
    session.clear()
    session.permanent = True
    session["id_cuenta"] = cuenta["id"]
    return jsonify(usuario=cuenta)


@bp.route("/salir", methods=["GET", "POST"])
def salir():
    session.clear()
    return jsonify(mensaje="Sesión cerrada.")


@bp.get("/yo")
@login_requerido
def yo():
    return jsonify(usuario=usuario_actual())
