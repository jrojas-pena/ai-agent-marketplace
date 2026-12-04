"""API del catálogo, las ejecuciones y el crédito."""
import re
import secrets
from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, jsonify, request

from . import marketplace as negocio
from .db import confirmar, consultar, ejecutar
from .seguridad import login_requerido, rol_requerido, usuario_actual

bp = Blueprint("marketplace", __name__, url_prefix="/api")


@bp.before_request
def verificar_caso():
    if current_app.config["CASO"]["clave"] != "marketplace":
        abort(404)


def datos():
    cuerpo = request.get_json(silent=True)
    if not isinstance(cuerpo, dict):
        abort(400, "Se requiere un objeto JSON.")
    return cuerpo


def texto(cuerpo, campo, maximo):
    valor = cuerpo.get(campo)
    if not isinstance(valor, str) or not valor.strip() or len(valor) > maximo:
        abort(400, f"Campo inválido: {campo}.")
    return valor.strip()


def entero(cuerpo, campo, minimo=1, maximo=2_147_483_647):
    valor = cuerpo.get(campo)
    if type(valor) is not int or not minimo <= valor <= maximo:
        abort(400, f"Campo inválido: {campo}.")
    return valor


@bp.get("/marketplace")
@login_requerido
def panel():
    usuario = usuario_actual()
    cuenta_id = usuario["id"]
    billetera = consultar("SELECT saldo,codigo FROM billeteras WHERE cuenta_id=%s", (cuenta_id,), uno=True)
    agentes = consultar(
        "SELECT id,nombre,descripcion,categoria,precio,modelo,endpoint,estado FROM agentes "
        "WHERE estado='aprobado' OR autor_id=%s OR %s='admin' ORDER BY id", (cuenta_id, usuario["rol"]),
    )
    pendientes = []
    if usuario["rol"] == "admin":
        pendientes = consultar("SELECT id,nombre,email,rol FROM cuentas WHERE estado='pendiente' ORDER BY id")
    return jsonify(
        billetera=billetera, agentes=agentes, pendientes=pendientes,
        programaciones=consultar(
            "SELECT id,agente_id,prompt,intervalo,umbral,proxima,armada FROM programaciones "
            "WHERE cuenta_id=%s ORDER BY id DESC", (cuenta_id,),
        ),
        movimientos=consultar(
            "SELECT importe,concepto,otra_cuenta_id,ejecucion_id,fecha FROM movimientos "
            "WHERE cuenta_id=%s ORDER BY id DESC LIMIT 100", (cuenta_id,),
        ),
    )


@bp.post("/cuentas/<int:cuenta_id>/revision")
@rol_requerido("admin")
def revisar_cuenta(cuenta_id):
    decision = datos().get("decision")
    if decision == "aprobar":
        return jsonify(correo_enviado=negocio.activar(cuenta_id))
    if decision != "rechazar":
        abort(400, "Decisión inválida.")
    cuenta = consultar("SELECT estado FROM cuentas WHERE id=%s FOR UPDATE", (cuenta_id,), uno=True)
    if not cuenta:
        abort(404)
    if cuenta["estado"] != "pendiente":
        abort(409, "La cuenta ya fue revisada.")
    ejecutar("UPDATE cuentas SET estado='rechazado' WHERE id=%s", (cuenta_id,))
    confirmar()
    return jsonify(estado="rechazado")


@bp.post("/credencial")
@login_requerido
def emitir_credencial():
    usuario = usuario_actual()
    negocio.billetera(usuario["id"])
    clave = secrets.token_urlsafe(32)
    ejecutar("UPDATE billeteras SET huella=%s WHERE cuenta_id=%s", (negocio.huella(clave), usuario["id"]))
    confirmar()
    return jsonify(clave=clave)


@bp.post("/agentes")
@rol_requerido("desarrollador")
def proponer_agente():
    cuerpo = datos()
    endpoint = texto(cuerpo, "endpoint", 500)
    try:
        url = urlsplit(endpoint)
        valida = url.scheme in ("http", "https") and url.hostname and not url.username and not url.password
    except ValueError:
        valida = False
    if not valida:
        abort(400, "El endpoint debe ser una URL HTTP o HTTPS.")
    agente = ejecutar(
        "INSERT INTO agentes (autor_id,nombre,descripcion,precio,categoria,endpoint,modelo) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (usuario_actual()["id"], texto(cuerpo, "nombre", 120), texto(cuerpo, "descripcion", 4000),
         entero(cuerpo, "precio"), texto(cuerpo, "categoria", 100), endpoint, texto(cuerpo, "modelo", 160)),
    )
    confirmar()
    return jsonify(id=agente), 201


@bp.post("/agentes/<int:agente_id>/revision")
@rol_requerido("admin")
def revisar_agente(agente_id):
    decision = datos().get("decision")
    if decision not in ("aprobado", "rechazado"):
        abort(400, "Decisión inválida.")
    agente = consultar("SELECT estado FROM agentes WHERE id=%s FOR UPDATE", (agente_id,), uno=True)
    if not agente:
        abort(404)
    if agente["estado"] != "pendiente":
        abort(409, "El agente ya fue revisado.")
    ejecutar("UPDATE agentes SET estado=%s WHERE id=%s", (decision, agente_id))
    confirmar()
    return jsonify(estado=decision)


@bp.post("/ejecuciones")
def ejecutar_manual():
    autorizacion = request.headers.get("Authorization", "")
    esquema, _, clave_api = autorizacion.partition(" ")
    if esquema.lower() != "bearer" or not clave_api or len(clave_api) > 128:
        abort(401, "Se requiere una clave de API válida.")
    huella = negocio.huella(clave_api)
    cuenta = consultar("SELECT cuenta_id FROM billeteras WHERE huella=%s", (huella,), uno=True)
    if not cuenta:
        abort(401, "Se requiere una clave de API válida.")
    cuenta = negocio.billetera(cuenta["cuenta_id"])
    if cuenta["huella"] != huella:
        abort(401, "Se requiere una clave de API válida.")
    cuerpo = datos()
    clave = request.headers.get("Idempotency-Key")
    if clave is not None and not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", clave):
        abort(400, "Idempotency-Key inválida.")
    identificador, nueva = negocio.ejecutar_agente(
        cuenta, entero(cuerpo, "agente_id"), texto(cuerpo, "prompt", 8000), clave,
    )
    if nueva:
        saldo = consultar("SELECT saldo FROM billeteras WHERE cuenta_id=%s", (cuenta["cuenta_id"],), uno=True)["saldo"]
        negocio.rearmar(cuenta["cuenta_id"], saldo)
    resultado = consultar(
        "SELECT id,agente_id,agente_nombre,costo,fecha,resultado FROM ejecuciones WHERE id=%s",
        (identificador,), uno=True,
    )
    confirmar()
    return jsonify(ejecucion=resultado), 201 if nueva else 200


@bp.get("/ejecuciones")
@login_requerido
def historial():
    antes = request.args.get("antes", type=int, default=9_223_372_036_854_775_807)
    return jsonify(ejecuciones=consultar(
        "SELECT id,agente_id,agente_nombre,costo,fecha,resultado,programacion_id FROM ejecuciones "
        "WHERE cuenta_id=%s AND id<%s ORDER BY id DESC LIMIT 100", (usuario_actual()["id"], antes),
    ))


@bp.post("/programaciones")
@login_requerido
def programar():
    cuerpo = datos()
    agente_id = entero(cuerpo, "agente_id")
    prompt = texto(cuerpo, "prompt", 8000)
    if ("intervalo" in cuerpo) == ("umbral" in cuerpo):
        abort(400, "Indique un intervalo en segundos o un umbral en centavos.")
    intervalo = entero(cuerpo, "intervalo", maximo=31_536_000) if "intervalo" in cuerpo else None
    umbral = entero(cuerpo, "umbral", minimo=0) if "umbral" in cuerpo else None
    cuenta_id = usuario_actual()["id"]
    negocio.billetera(cuenta_id)
    negocio.agente_publicado(agente_id)
    identificador = ejecutar(
        "INSERT INTO programaciones (cuenta_id,agente_id,prompt,intervalo,umbral,proxima) "
        "VALUES (%s,%s,%s,%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))",
        (cuenta_id, agente_id, prompt, intervalo, umbral, intervalo or 0),
    )
    confirmar()
    return jsonify(id=identificador), 201


@bp.post("/transferencias")
@login_requerido
def transferir():
    cuerpo = datos()
    importe = entero(cuerpo, "importe")
    origen_id = usuario_actual()["id"]
    destino = consultar(
        "SELECT id FROM cuentas WHERE email=%s AND estado='activo'",
        (texto(cuerpo, "email", 254).lower(),), uno=True,
    )
    if not destino:
        abort(404, "Cuenta destinataria activa no encontrada.")
    destino_id = destino["id"]
    if origen_id == destino_id:
        abort(400, "Seleccione otra cuenta.")
    primero, segundo = sorted((origen_id, destino_id))
    saldos = {identificador: negocio.billetera(identificador)["saldo"] for identificador in (primero, segundo)}
    if saldos[origen_id] < importe:
        abort(409, "Saldo insuficiente.")
    for cuenta_id, delta, otra in ((origen_id, -importe, destino_id), (destino_id, importe, origen_id)):
        ejecutar("UPDATE billeteras SET saldo=saldo+%s WHERE cuenta_id=%s", (delta, cuenta_id))
        ejecutar(
            "INSERT INTO movimientos (cuenta_id,importe,concepto,otra_cuenta_id) VALUES (%s,%s,'transferencia',%s)",
            (cuenta_id, delta, otra),
        )
    negocio.rearmar(origen_id, saldos[origen_id] - importe)
    confirmar()
    return jsonify(saldo=saldos[origen_id] - importe)
