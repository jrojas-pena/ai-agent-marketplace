"""Operaciones transaccionales compartidas entre el negocio y el robot."""
import hashlib
import re
import secrets

from flask import abort
from requests import RequestException
from werkzeug.exceptions import HTTPException

from . import api_externa, correo
from .db import confirmar, consultar, ejecutar


def huella(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def perfil_completo(nombre, email):
    return bool(nombre.strip() and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))


def enviar_clave(email, clave):
    return correo.enviar(email, "Credencial de AI Agent Marketplace", f"Clave de API: {clave}")


def activar(id_cuenta):
    cuenta = consultar(
        "SELECT id, nombre, email, estado, rol FROM cuentas WHERE id=%s FOR UPDATE",
        (id_cuenta,), uno=True,
    )
    if not cuenta:
        abort(404)
    if cuenta["estado"] != "pendiente":
        abort(409, "La cuenta ya fue revisada.")
    if cuenta["rol"] not in ("empresa", "desarrollador") or not perfil_completo(cuenta["nombre"], cuenta["email"]):
        abort(422, "El perfil está incompleto.")

    clave = secrets.token_urlsafe(32)
    ejecutar("INSERT INTO billeteras (cuenta_id,codigo,huella) VALUES (%s,%s,%s)",
             (id_cuenta, secrets.token_hex(12), huella(clave)))
    referido = consultar("SELECT referidor_id FROM referidos WHERE invitado_id=%s", (id_cuenta,), uno=True)
    if referido:
        referidor = referido["referidor_id"]
        ejecutar("UPDATE billeteras SET saldo=saldo+500 WHERE cuenta_id=%s", (referidor,))
        ejecutar(
            "INSERT INTO movimientos (cuenta_id,importe,concepto,otra_cuenta_id) VALUES (%s,500,'referido',%s)",
            (referidor, id_cuenta),
        )
    ejecutar("UPDATE cuentas SET estado='activo' WHERE id=%s", (id_cuenta,))
    confirmar()
    return enviar_clave(cuenta["email"], clave)


def agente_publicado(agente_id):
    agente = consultar(
        "SELECT id,nombre,modelo,precio FROM agentes WHERE id=%s AND estado='aprobado'", (agente_id,), uno=True,
    )
    if not agente:
        abort(404, "Agente publicado no encontrado.")
    return agente


def billetera(cuenta_id):
    cuenta = consultar(
        "SELECT b.*,c.estado FROM billeteras b JOIN cuentas c ON c.id=b.cuenta_id "
        "WHERE b.cuenta_id=%s FOR UPDATE OF b", (cuenta_id,), uno=True,
    )
    if not cuenta or cuenta["estado"] != "activo":
        abort(403, "La cuenta debe estar activa.")
    return cuenta


def rearmar(cuenta_id, saldo):
    ejecutar(
        "UPDATE programaciones SET armada=TRUE,proxima=UTC_TIMESTAMP(6) "
        "WHERE cuenta_id=%s AND armada=FALSE AND umbral >= %s", (cuenta_id, saldo),
    )


def ejecutar_agente(cuenta, agente_id, prompt, clave=None, programacion=None):
    """Requiere el bloqueo de la billetera durante toda la operación."""
    cuenta_id = cuenta["cuenta_id"]
    solicitud = huella(f"{agente_id}:{prompt}")
    if clave:
        anterior = consultar(
            "SELECT id,solicitud FROM ejecuciones WHERE cuenta_id=%s AND clave_reintento=%s",
            (cuenta_id, clave), uno=True,
        )
        if anterior:
            if anterior["solicitud"] != solicitud:
                abort(409, "La clave de reintento corresponde a otra solicitud.")
            return anterior["id"], False
    agente = agente_publicado(agente_id)
    precio = agente["precio"]
    if cuenta["saldo"] < precio:
        abort(409, "Saldo insuficiente.")

    try:
        respuesta = api_externa.post(api_externa.url("chat/completions"), {
            "model": agente["modelo"], "messages": [{"role": "user", "content": prompt}],
        })
        respuesta.raise_for_status()
        resultado = respuesta.json()["choices"][0]["message"]["content"]
        if not isinstance(resultado, str):
            raise ValueError("Resultado inesperado")
    except (api_externa.ErrorApiExterna, RequestException, ValueError, KeyError, IndexError, TypeError):
        abort(502, "OpenRouter no devolvió un resultado válido.")

    ejecucion = ejecutar(
        "INSERT INTO ejecuciones (cuenta_id,agente_id,agente_nombre,programacion_id,clave_reintento,solicitud,costo,resultado) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (cuenta_id, agente_id, agente["nombre"], programacion, clave, solicitud, precio, resultado[:2000]),
    )
    ejecutar("UPDATE billeteras SET saldo=saldo-%s WHERE cuenta_id=%s", (precio, cuenta_id))
    ejecutar("INSERT INTO movimientos (cuenta_id,importe,concepto,ejecucion_id) VALUES (%s,%s,'ejecucion',%s)",
             (cuenta_id, -precio, ejecucion))
    return ejecucion, True


def despachar(id_programacion, cuenta_id):
    # La billetera se bloquea primero, igual que en todos los cambios de saldo.
    cuenta = billetera(cuenta_id)
    tarea = consultar(
        "SELECT * FROM programaciones WHERE id=%s AND proxima<=UTC_TIMESTAMP(6) FOR UPDATE",
        (id_programacion,), uno=True,
    )
    if not tarea:
        return
    if tarea["umbral"] is not None:
        if not tarea["armada"] or cuenta["saldo"] <= tarea["umbral"]:
            ejecutar("UPDATE programaciones SET proxima=TIMESTAMPADD(SECOND,1,UTC_TIMESTAMP(6)) WHERE id=%s",
                     (id_programacion,))
            return
    try:
        ejecutar_agente(cuenta, tarea["agente_id"], tarea["prompt"], programacion=id_programacion)
    except HTTPException as error:
        if error.code not in (404, 409, 502):
            raise
        ejecutar("UPDATE programaciones SET proxima=TIMESTAMPADD(SECOND,10,UTC_TIMESTAMP(6)) WHERE id=%s",
                 (id_programacion,))
        return

    if tarea["intervalo"] is not None:
        ejecutar("UPDATE programaciones SET proxima=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)) WHERE id=%s",
                 (tarea["intervalo"], id_programacion))
    else:
        ejecutar("UPDATE programaciones SET armada=FALSE WHERE id=%s", (id_programacion,))
    saldo = consultar("SELECT saldo FROM billeteras WHERE cuenta_id=%s", (cuenta_id,), uno=True)["saldo"]
    rearmar(cuenta_id, saldo)
