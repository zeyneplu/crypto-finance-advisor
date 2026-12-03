"""Crypto Finance Advisor backend (Flask application factory)."""
from flask import Flask, jsonify
from flask_cors import CORS

from . import db, expenses, market_api, signals_api
from .categorizer import ExpenseCategorizer
from .config import DISCLAIMER, load_config
from .market import MarketClient



def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024  # 1 MB: bounds CSV uploads
    app.config.update(load_config())
    if overrides:
        app.config.update(overrides)

    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGIN"]}})

    db.init_app(app)
    app.extensions["categorizer"] = ExpenseCategorizer.from_seed()
    app.extensions["market"] = MarketClient(mode=app.config["MARKET_DATA_MODE"])
    app.register_blueprint(market_api.bp)
    app.register_blueprint(signals_api.bp)
    app.register_blueprint(expenses.bp)

    @app.get("/api/health")
    def health():
        return jsonify(
            status="ok",
            market_data_mode=app.config["MARKET_DATA_MODE"],
            disclaimer=DISCLAIMER,
        )

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify(error="not found"), 404

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify(error="upload is larger than 1 MB"), 413

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify(error="method not allowed"), 405

    return app
