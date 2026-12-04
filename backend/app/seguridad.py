"""Utilidades de autenticación y autorización."""
from functools import wraps

from flask import abort, g, session

from .db import consultar


def usuario_actual():
    if "id_cuenta" not in session:
        return None
    if "usuario" not in g:
        g.usuario = consultar(
            "SELECT id,nombre,email,rol FROM cuentas WHERE id=%s AND estado='activo'",
            (session["id_cuenta"],), uno=True,
        )
    return g.usuario


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if usuario_actual() is None:
            abort(401)
        return vista(*args, **kwargs)

    return envoltura


def rol_requerido(*roles):
    """Uso: @rol_requerido("admin") debajo de la definición de la ruta."""

    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            usuario = usuario_actual()
            if usuario is None:
                abort(401)
            if usuario["rol"] not in roles:
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador
