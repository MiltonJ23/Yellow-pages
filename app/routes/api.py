import sqlite3
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from app.models import EmployeeModel, OTPModel
from app.utils.images import (
    InvalidImageError,
    delete_profile_photo,
    save_profile_photo,
)
from app.utils.excel import (
    functools.wraps,
    send_file,
    session,
    AdminModel,
)
from app.utils.mailer import MailDeliveryError, send_otp_email

api_bp = Blueprint("api", __name__, url_prefix="/api")

EDIT_TOKEN_SALT = "employee-profile-edit"
EDIT_TOKEN_MAX_AGE = 900  # 15 minutes pour soumettre les modifications après vérification OTP


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if session.get("is_admin") is not True:
            return jsonify({"error": "Accès réservé à l'administrateur."}), 401
        return view_func(*args, **kwargs)
    return wrapped

def _with_photo_url(employee: dict) -> dict:
    """Ajoute l'URL publique de la photo au dictionnaire employé."""
    data = dict(employee)
    filename = data.get("photo_filename") or current_app.config.get(
        "DEFAULT_AVATAR", "default-avatar.png"
    )
    data["photo_url"] = f"/data/{filename}"
    return data


def _generate_edit_token(employee_id: int) -> str:
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    return serializer.dumps({"employee_id": employee_id}, salt=EDIT_TOKEN_SALT)


def _verify_edit_token(token: str | None, expected_employee_id: int) -> tuple[bool, str]:
    if session.get("is_admin") is True:
            return True, "Admin autorisé."
    if not token:
        return False, "Jeton d'autorisation manquant. Veuillez vérifier votre code OTP."
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    try:
        payload = serializer.loads(
            token, salt=EDIT_TOKEN_SALT, max_age=EDIT_TOKEN_MAX_AGE
        )
    except SignatureExpired:
        return False, "Votre session d'édition a expiré. Veuillez redemander un code OTP."
    except BadSignature:
        return False, "Jeton d'autorisation invalide."

    if payload.get("employee_id") != expected_employee_id:
        return False, "Ce jeton ne correspond pas à cette fiche employé."

    return True, "OK"


def _extract_payload() -> dict:
    """Récupère les données depuis JSON ou form-data."""
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()

# ---------------------------------------------------------------------------
# Administration & Import/Export Excel de masse
# ---------------------------------------------------------------------------

@api_bp.post("/admin/login")
def admin_login():
    data = _extract_payload()
    password = str(data.get("password", ""))

    if not AdminModel.verify_password(password):
        return jsonify({"error": "Mot de passe administrateur incorrect."}), 401

    session["is_admin"] = True
    return jsonify({"message": "Connexion administrateur réussie.", "is_admin": True})


@api_bp.post("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return jsonify({"message": "Déconnecté.", "is_admin": False})


@api_bp.get("/admin/status")
def admin_status():
    return jsonify({"is_admin": session.get("is_admin") is True})


@api_bp.get("/admin/employees")
@admin_required
def admin_list_all_employees():
    """Liste tous les employés (y compris inactifs) pour le tableau de bord admin."""
    search = request.args.get("q")
    department = request.args.get("department")
    agency = request.args.get("agency")
    employees = EmployeeModel.list_employees(
        search=search,
        department=department,
        agency=agency,
        active_only=False,
    )
    return jsonify({
        "count": len(employees),
        "employees": [_with_photo_url(emp) for emp in employees],
    })


@api_bp.get("/admin/template")
@admin_required
def download_excel_template():
    """Télécharge le fichier Excel modèle pré-rempli avec les employés actuels."""
    employees = EmployeeModel.list_all_for_export()
    excel_stream = generate_employees_template(employees)

    return send_file(
        excel_stream,
        as_attachment=True,
        download_name="annuaire_employes_modele.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@api_bp.post("/admin/import")
@admin_required
def import_excel_employees():
    """Met à jour et crée les employés en masse à partir du fichier .xlsx uploadé."""
    excel_file = request.files.get("file")

    try:
        valid_rows, row_errors = parse_employees_excel(excel_file)
        if not valid_rows:
            return jsonify({
                "error": "Aucune ligne valide trouvée dans le fichier.",
                "details": row_errors,
            }), 400

        stats = EmployeeModel.bulk_upsert_from_excel(valid_rows)
        return jsonify({
            "message": f"Import terminé : {stats['updated']} mis à jour, {stats['created']} ajoutés.",
            "created": stats["created"],
            "updated": stats["updated"],
            "errors": row_errors,
        })

    except ExcelImportError as exc:
        return jsonify({"error": str(exc)}), 400
# ---------------------------------------------------------------------------
# Lecture & Recherche
# ---------------------------------------------------------------------------

@api_bp.get("/employees")
def list_employees():
    search = request.args.get("q") or request.args.get("search")
    department = request.args.get("department")
    agency = request.args.get("agency")

    employees = EmployeeModel.list_employees(
        search=search,
        department=department,
        agency=agency,
    )
    return jsonify({
        "count": len(employees),
        "employees": [_with_photo_url(emp) for emp in employees],
    })


@api_bp.get("/filters")
def get_filters():
    """Retourne les listes distinctes de départements et d'agences."""
    return jsonify({
        "departments": EmployeeModel.get_departments(),
        "agencies": EmployeeModel.get_agencies(),
    })


@api_bp.get("/employees/<int:employee_id>")
def get_employee(employee_id: int):
    employee = EmployeeModel.get_by_id(employee_id)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404
    return jsonify({"employee": _with_photo_url(employee)})


# ---------------------------------------------------------------------------
# Création d'une fiche employé
# ---------------------------------------------------------------------------

@api_bp.post("/employees")
def create_employee():
    data = _extract_payload()
    required = ["first_name", "last_name", "email", "job_title", "department"]
    missing = [f for f in required if not str(data.get(f, "")).strip()]

    if missing:
        return jsonify({
            "error": f"Champs obligatoires manquants : {', '.join(missing)}"
        }), 400

    photo_file = request.files.get("photo")
    saved_photo: str | None = None

    try:
        if photo_file and photo_file.filename:
            saved_photo = save_profile_photo(photo_file)
            data["photo_filename"] = saved_photo

        new_id = EmployeeModel.create(data)
        created = EmployeeModel.get_by_id(new_id)
        return jsonify({
            "message": "Employé ajouté avec succès.",
            "employee": _with_photo_url(created),
        }), 201

    except InvalidImageError as exc:
        return jsonify({"error": str(exc)}), 400
    except sqlite3.IntegrityError:
        if saved_photo:
            delete_profile_photo(saved_photo)
        return jsonify({"error": "Cette adresse e-mail existe déjà dans l'annuaire."}), 409


# ---------------------------------------------------------------------------
# Flux OTP & Auto-édition du profil
# ---------------------------------------------------------------------------

@api_bp.post("/employees/<int:employee_id>/otp/request")
def request_profile_otp(employee_id: int):
    employee = EmployeeModel.get_by_id(employee_id)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404

    expiry = current_app.config.get("OTP_EXPIRY_MINUTES", 10)
    otp_code = OTPModel.create_otp(employee_id, expiry_minutes=expiry)

    try:
        send_otp_email(
            recipient_email=employee["email"],
            first_name=employee["first_name"],
            otp_code=otp_code,
        )
    except MailDeliveryError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({
        "message": f"Un code de vérification a été envoyé à {employee['email']}.",
        "expires_in_minutes": expiry,
    })


@api_bp.post("/employees/<int:employee_id>/otp/verify")
def verify_profile_otp(employee_id: int):
    employee = EmployeeModel.get_by_id(employee_id)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404

    data = _extract_payload()
    submitted_code = str(data.get("otp", "")).strip()
    if not submitted_code:
        return jsonify({"error": "Veuillez saisir le code reçu par e-mail."}), 400

    max_attempts = current_app.config.get("OTP_MAX_ATTEMPTS", 5)
    is_valid, message = OTPModel.verify_and_consume(
        employee_id=employee_id,
        submitted_code=submitted_code,
        max_attempts=max_attempts,
    )

    if not is_valid:
        return jsonify({"error": message}), 401

    edit_token = _generate_edit_token(employee_id)
    return jsonify({
        "message": message,
        "edit_token": edit_token,
        "employee": _with_photo_url(employee),
    })


@api_bp.route("/employees/<int:employee_id>", methods=["PUT", "PATCH", "POST"])
def update_employee(employee_id: int):
    employee = EmployeeModel.get_by_id(employee_id)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404

    data = _extract_payload()
    edit_token = request.headers.get("X-Edit-Token") or data.get("edit_token")

    authorized, auth_msg = _verify_edit_token(edit_token, employee_id)
    if not authorized:
        return jsonify({"error": auth_msg}), 403

    photo_file = request.files.get("photo")
    remove_photo = str(data.get("remove_photo", "")).lower() in ("1", "true", "yes")
    old_photo = employee.get("photo_filename")
    new_photo: str | None = None

    try:
        if photo_file and photo_file.filename:
            new_photo = save_profile_photo(photo_file)
            data["photo_filename"] = new_photo
        elif remove_photo:
            data["photo_filename"] = current_app.config.get(
                "DEFAULT_AVATAR", "default-avatar.png"
            )

        EmployeeModel.update(employee_id, data)

        # Nettoie l'ancienne image uniquement après succès de la mise à jour SQLite
        if (new_photo or remove_photo) and old_photo and old_photo != data.get("photo_filename"):
            delete_profile_photo(old_photo)

        updated = EmployeeModel.get_by_id(employee_id)
        return jsonify({
            "message": "Profil mis à jour avec succès.",
            "employee": _with_photo_url(updated),
        })

    except InvalidImageError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        if new_photo:
            delete_profile_photo(new_photo)
        raise


@api_bp.delete("/employees/<int:employee_id>")
def deactivate_employee(employee_id: int):
    employee = EmployeeModel.get_by_id(employee_id)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404

    data = _extract_payload()
    edit_token = request.headers.get("X-Edit-Token") or data.get("edit_token")
    authorized, auth_msg = _verify_edit_token(edit_token, employee_id)
    if not authorized:
        return jsonify({"error": auth_msg}), 403

    EmployeeModel.deactivate(employee_id)
    return jsonify({"message": "Fiche employé archivée."})