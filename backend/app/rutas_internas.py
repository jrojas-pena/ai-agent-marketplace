"""Operaciones invocadas exclusivamente por el robot C++."""
import hmac

from flask import Blueprint, abort, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from . import marketplace
from .db import confirmar, consultar, revertir

bp = Blueprint("interno", __name__, url_prefix="/api/internal")


@bp.before_request
def verificar_token():
    recibido = request.headers.get("X-Internal-Token", "").encode()
    token = current_app.config["WORKER_TOKEN"].encode()
    if not token or not hmac.compare_digest(recibido, token):
        abort(401)
    if current_app.config["CASO"]["clave"] != "marketplace":
        abort(404)


@bp.post("/aprobaciones")
def aprobar():
    pendientes = consultar(
        "SELECT id,nombre,email FROM cuentas WHERE estado='pendiente' "
        "AND rol IN ('empresa','desarrollador') ORDER BY id",
    )
    aprobadas = 0
    sin_correo = 0
    for cuenta in pendientes:
        if not marketplace.perfil_completo(cuenta["nombre"], cuenta["email"]):
            continue
        try:
            enviado = marketplace.activar(cuenta["id"])
        except HTTPException as error:
            revertir()
            if error.code not in (404, 409, 422):
                raise
            continue
        aprobadas += 1
        sin_correo += not enviado
    return jsonify(aprobadas=aprobadas, sin_correo=sin_correo)


@bp.post("/despacho")
def despacho():
    pendientes = consultar(
        "SELECT p.id,p.cuenta_id FROM programaciones p JOIN cuentas c ON c.id=p.cuenta_id JOIN billeteras b ON b.cuenta_id=p.cuenta_id "
        "WHERE p.proxima<=UTC_TIMESTAMP(6) AND (p.intervalo IS NOT NULL OR (p.armada=TRUE AND b.saldo>p.umbral)) "
        "AND c.estado='activo' ORDER BY p.proxima,p.id LIMIT 1",
    )
    for tarea in pendientes:
        marketplace.despachar(tarea["id"], tarea["cuenta_id"])
        confirmar()
    return jsonify(revisadas=len(pendientes))
