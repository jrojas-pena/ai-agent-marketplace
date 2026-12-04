"""Fábrica de la aplicación Flask."""
import logging

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from . import db, rutas_auth, rutas_generales, rutas_internas, rutas_marketplace
from .config import cargar_configuracion


def create_app() -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.update(cargar_configuracion())

    app.register_blueprint(rutas_generales.bp)
    app.register_blueprint(rutas_auth.bp)
    app.register_blueprint(rutas_internas.bp)
    app.register_blueprint(rutas_marketplace.bp)
    app.teardown_appcontext(db.cerrar)

    @app.errorhandler(HTTPException)
    def error_http(error):
        return jsonify(error=error.description or error.name), error.code

    @app.errorhandler(Exception)
    def error_inesperado(error):
        app.logger.exception("Error no controlado")
        return jsonify(error="Error interno del servidor."), 500

    return app
