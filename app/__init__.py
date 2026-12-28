import os
from pathlib import Path
import click
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from app import db
from app.config import BASE_DIR, config_by_name, require_secret_key
from app.routes.api import api_bp
from app.routes.views import views_bp


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.getenv("FLASK_ENV", "development")
    cfg_class = config_by_name.get(env, config_by_name["development"])

    app = Flask(__name__, static_folder=None)
    app.config.from_object(cfg_class)
    app.config["SECRET_KEY"] = require_secret_key()

    # S'assure que les dossiers de stockage existent
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db_path = app.config["DATABASE_PATH"]
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # Initialisation SQLite & CLI (flask init-db)
    db.init_app(app)

    # Commande CLI complémentaire : flask seed-db
    @app.cli.command("seed-db")
    def seed_db_command() -> None:
        """Insère les données de démonstration depuis database/seed.sql."""
        seed_path = BASE_DIR / "database" / "seed.sql"
        if not seed_path.is_file():
            raise click.ClickException(f"Fichier introuvable : {seed_path}")
        conn = db.get_db()
        with open(seed_path, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        click.echo("Données de démonstration insérées avec succès.")

    # Enregistrement des routes
    app.register_blueprint(api_bp)
    app.register_blueprint(views_bp)

    # Gestionnaires d'erreurs JSON pour l'API REST
    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        if request.path.startswith("/api/"):
            if exc.code == 413:
                return jsonify({
                    "error": "Le fichier envoyé dépasse la taille maximale autorisée (5 Mo)."
                }), 413
            return jsonify({"error": exc.description or "Erreur HTTP"}), exc.code
        return exc

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc: Exception):
        app.logger.exception("Erreur serveur non gérée : %s", exc)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Erreur interne du serveur."}), 500
        raise exc

    return app