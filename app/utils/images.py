import uuid
from pathlib import Path
from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage


class InvalidImageError(Exception):
    """Levée lorsque le fichier envoyé n'est pas une image valide ou autorisée."""


def _get_extension(filename: str) -> str:
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower().strip()


def is_allowed_extension(filename: str) -> bool:
    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    return _get_extension(filename) in allowed


def save_profile_photo(file_storage: FileStorage | None, max_size: tuple[int, int] = (600, 600)) -> str:
    """
    Valide, redimensionne et enregistre une photo de profil dans UPLOAD_FOLDER (data/).
    Retourne uniquement le nom du fichier généré (ex: '9f8e7d6c5b4a.jpg').
    """
    if file_storage is None or not file_storage.filename:
        raise InvalidImageError("Aucun fichier image fourni.")

    raw_ext = _get_extension(file_storage.filename)
    if not is_allowed_extension(file_storage.filename):
        raise InvalidImageError("Format non autorisé. Utilisez PNG, JPG ou WEBP.")

    # Normalise jpeg -> jpg
    ext = "jpg" if raw_ext == "jpeg" else raw_ext

    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as img:
            img.verify()

        # Réouvre l'image après verify() pour le traitement des pixels
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as img:
            img = ImageOps.exif_transpose(img)
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Convertit en RGB si sauvegarde en JPEG (gère la transparence PNG/RGBA)
            if ext == "jpg" and img.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", img.size, (255, 255, 255))
                alpha_img = img.convert("RGBA")
                background.paste(alpha_img, mask=alpha_img.split()[-1])
                img = background
            elif ext == "jpg" and img.mode != "RGB":
                img = img.convert("RGB")

            upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
            upload_dir.mkdir(parents=True, exist_ok=True)

            filename = f"{uuid.uuid4().hex}.{ext}"
            destination = upload_dir / filename

            save_kwargs = {"optimize": True}
            if ext in ("jpg", "webp"):
                save_kwargs["quality"] = 85

            img.save(destination, **save_kwargs)
            return filename

    except (UnidentifiedImageError, OSError) as exc:
        raise InvalidImageError("Le fichier envoyé est corrompu ou n'est pas une image valide.") from exc


def delete_profile_photo(filename: str | None) -> None:
    """
    Supprime une ancienne photo dans data/ tout en protégeant default-avatar.png
    et en bloquant toute tentative de traversée de répertoire.
    """
    default_avatar = current_app.config.get("DEFAULT_AVATAR", "default-avatar.png")
    if not filename or filename == default_avatar:
        return

    safe_name = Path(filename).name
    if safe_name != filename:
        return

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target_path = (upload_dir / safe_name).resolve()

    if target_path.parent == upload_dir and target_path.is_file():
        target_path.unlink(missing_ok=True)