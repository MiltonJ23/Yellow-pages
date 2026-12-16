import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    DEBUG = False
    TESTING = False
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")

    # Stockage SQLite & fichiers
    DATABASE_PATH = str(BASE_DIR / "database" / "yellowpages.db")
    SCHEMA_PATH = str(BASE_DIR / "database" / "schema.sql")
    UPLOAD_FOLDER = str(BASE_DIR / "data")
    DEFAULT_AVATAR = "default-avatar.png"
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 Mo max par photo

    # Paramètres OTP (auto-édition profil)
    OTP_EXPIRY_MINUTES = 10
    OTP_MAX_ATTEMPTS = 5

    # Configuration Mail (Flask-Mail ou smtplib)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", MAIL_USERNAME)


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    DEBUG = True
    DATABASE_PATH = ":memory:"


class ProductionConfig(Config):
    SECRET_KEY = os.getenv("SECRET_KEY")  # Doit obligatoirement venir de l'environnement


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}