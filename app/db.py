import sqlite3
import click
from flask import current_app, g


def get_db() -> sqlite3.Connection:
    """Ouvre ou réutilise la connexion SQLite pour la requête en cours."""
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row  # Permet d'accéder aux colonnes par nom
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e=None) -> None:
    """Ferme proprement la connexion à la fin de la requête."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Exécute database/schema.sql pour créer les tables et index."""
    db = get_db()
    schema_path = current_app.config["SCHEMA_PATH"]
    with open(schema_path, "r", encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()


@click.command("init-db")
def init_db_command() -> None:
    """Commande CLI : flask init-db"""
    init_db()
    click.echo("Base de données SQLite initialisée avec succès.")


def init_app(app) -> None:
    """Enregistre les hooks et commandes CLI sur l'application Flask."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)