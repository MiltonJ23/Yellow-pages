from pathlib import Path
from flask import Blueprint, abort, current_app, send_from_directory

views_bp = Blueprint("views", __name__)


def _public_dir() -> Path:
    configured = current_app.config.get("PUBLIC_FOLDER")
    if configured:
        return Path(configured)
    return Path(current_app.root_path).parent / "public"


# ---------------------------------------------------------------------------
# Médias & Avatars (dossier data/)
# ---------------------------------------------------------------------------

@views_bp.get("/data/<path:filename>")
def serve_avatar(filename: str):
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    default_avatar = current_app.config.get("DEFAULT_AVATAR", "default-avatar.png")

    target = upload_dir / filename
    if not target.is_file():
        if (upload_dir / default_avatar).is_file():
            return send_from_directory(upload_dir, default_avatar)
        abort(404)

    return send_from_directory(upload_dir, filename)


# ---------------------------------------------------------------------------
# Pages Frontend (dossier public/)
# ---------------------------------------------------------------------------

@views_bp.get("/")
def index_page():
    return send_from_directory(_public_dir(), "index.html")


@views_bp.get("/profile")
@views_bp.get("/profile/<int:employee_id>")
def profile_page(employee_id: int | None = None):
    return send_from_directory(_public_dir(), "profile.html")


@views_bp.get("/manage")
def manage_page():
    return send_from_directory(_public_dir(), "manage.html")

@views_bp.get("/admin")
def admin_page():
    return send_from_directory(_public_dir(), "admin.html")


@views_bp.get("/<path:filename>")
def public_assets(filename: str):
    """Sert les fichiers CSS, JS et assets statiques de public/."""
    public_dir = _public_dir()
    target = (public_dir / filename).resolve()

    if public_dir.resolve() not in target.parents or not target.is_file():
        abort(404)

    return send_from_directory(public_dir, filename)