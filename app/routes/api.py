import sqlite3
from functools import wraps
import math
from flask import Blueprint, current_app, jsonify, request, send_file, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from app.models import AdminModel, EmployeeModel, OTPModel
from io import BytesIO
from flask import Blueprint, current_app, jsonify, request, send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.utils.excel import (
    ExcelImportError,
    generate_employees_template,
    parse_employees_excel,
)
from app.utils.images import (
    InvalidImageError,
    delete_profile_photo,
    save_profile_photo,
)
from app.utils.mailer import MailDeliveryError, send_otp_email

api_bp = Blueprint("api", __name__, url_prefix="/api")

EDIT_TOKEN_SALT = "employee-profile-edit"
EDIT_TOKEN_MAX_AGE = 900  # 15 minutes pour soumettre les modifications après vérification OTP

EXCEL_COLUMNS = [
    ("email", "email", 32),
    ("first_name", "first_name", 20),
    ("last_name", "last_name", 20),
    ("job_title", "job_title", 28),
    ("department", "department", 24),
    ("agency", "agency", 22),
    ("extension", "extension", 14),
    ("phone", "phone", 20),
    ("whatsapp_number", "whatsapp_number", 20),
    ("personnal_phone", "personnal_phone", 20),
]

HEADER_ALIASES = {
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "adresse e-mail": "email",
    "first_name": "first_name",
    "firstname": "first_name",
    "prenom": "first_name",
    "prénom": "first_name",
    "last_name": "last_name",
    "lastname": "last_name",
    "nom": "last_name",
    "job_title": "job_title",
    "jobtitle": "job_title",
    "poste": "job_title",
    "fonction": "job_title",
    "department": "department",
    "departement": "department",
    "département": "department",
    "agency": "agency",
    "agence": "agency",
    "extension": "extension",
    "poste interne": "extension",
    "phone": "phone",
    "telephone": "phone",
    "téléphone": "phone",
    "telephone pro": "phone",
    "whatsapp_number": "whatsapp_number",
    "whatsapp": "whatsapp_number",
    "personnal_phone": "personnal_phone",
    "personal_phone": "personnal_phone",
    "telephone personnel": "personnal_phone",
}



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
    # L'administrateur connecté peut modifier directement n'importe quel profil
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


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if session.get("is_admin") is not True:
            return jsonify({"error": "Accès réservé à l'administrateur."}), 401
        return view_func(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------------------
# Lecture & Recherche
# ---------------------------------------------------------------------------

@api_bp.get("/employees")
def list_employees():
    search = request.args.get("q") or request.args.get("search")
    department = request.args.get("department")
    agency = request.args.get("agency")

    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=12, type=int)
    page = max(1, page)
    per_page = min(max(1, per_page), 60)

    employees, total = EmployeeModel.list_employees(
        search=search,
        department=department,
        agency=agency,
        page=page,
        per_page=per_page,
    )
    total_pages = max(1, math.ceil(total / per_page))

    return jsonify({
        "count": len(employees),
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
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
    is_admin = session.get("is_admin") is True
    employee = EmployeeModel.get_by_id(employee_id, include_inactive=is_admin)
    if employee is None:
        return jsonify({"error": "Employé introuvable."}), 404

    data = _extract_payload()
    if not is_admin:
        data.pop("is_active", None)  # Seul l'admin peut modifier le statut actif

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
    employees, total = EmployeeModel.list_employees(
        search=search,
        department=department,
        agency=agency,
        active_only=False,
    )
    return jsonify({
        "count": total,
        "employees": [_with_photo_url(emp) for emp in employees],
    })


@api_bp.get("/admin/template")
@admin_required
def download_excel_template():
    wb = Workbook()
    ws = wb.active
    ws.title = "Collaborateurs"
    ws.freeze_panes = "A2"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    for col_idx, (_, header_label, col_width) in enumerate(EXCEL_COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header_label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        col_letter = cell.column_letter
        ws.column_dimensions[col_letter].width = col_width

    ws.row_dimensions[1].height = 24

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="modele_annuaire_mupeci.xlsx",
    )


@api_bp.post("/admin/import")
@admin_required
def import_excel_employees():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Veuillez sélectionner un fichier Excel (.xlsx)."}), 400

    if not uploaded.filename.lower().endswith(".xlsx"):
        return jsonify({"error": "Format invalide. Seuls les fichiers .xlsx sont acceptés."}), 400

    try:
        wb = load_workbook(filename=BytesIO(uploaded.read()), data_only=True)
    except Exception:
        return jsonify({"error": "Impossible de lire le fichier Excel fourni."}), 400

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return jsonify({"error": "Le fichier Excel est vide."}), 400

    raw_headers = rows[0]
    col_mapping: dict[int, str] = {}
    for idx, raw_name in enumerate(raw_headers):
        if raw_name is None:
            continue
        normalized = str(raw_name).strip().lower()
        if normalized in HEADER_ALIASES:
            col_mapping[idx] = HEADER_ALIASES[normalized]

    if "email" not in col_mapping.values():
        return jsonify({"error": "La colonne obligatoire 'email' est absente de l'en-tête."}), 400

    db = get_db()
    updated_count = 0
    created_count = 0
    unchanged_count = 0
    errors: list[str] = []

    for row_num, row_values in enumerate(rows[1:], start=2):
        # Ignore les lignes totalement vides
        if not row_values or all(v is None or str(v).strip() == "" for v in row_values):
            continue

        filled_fields: dict[str, str] = {}
        for col_idx, field_name in col_mapping.items():
            if col_idx >= len(row_values):
                continue
            val = row_values[col_idx]
            if val is not None:
                cleaned = str(val).strip()
                if cleaned != "":
                    filled_fields[field_name] = cleaned

        email = filled_fields.pop("email", "").lower()
        if not email or "@" not in email:
            errors.append(f"Ligne {row_num} ignorée : adresse e-mail manquante ou invalide.")
            continue

        existing = db.execute(
            "SELECT * FROM employees WHERE LOWER(email) = ?",
            (email,),
        ).fetchone()

        if existing is not None:
            # Ne met à jour que les colonnes effectivement remplies dans le fichier Excel
            if not filled_fields:
                unchanged_count += 1
                continue

            set_clauses = [f"{col} = ?" for col in filled_fields.keys()]
            set_clauses.append("updated_at = CURRENT_TIMESTAMP")
            params = list(filled_fields.values()) + [existing["id"]]

            db.execute(
                f"UPDATE employees SET {', '.join(set_clauses)} WHERE id = ?",
                params,
            )
            updated_count += 1
        else:
            # Création d'une nouvelle fiche si les champs obligatoires sont présents
            required_for_new = ("first_name", "last_name", "job_title", "department")
            missing = [f for f in required_for_new if f not in filled_fields]
            if missing:
                errors.append(
                    f"Ligne {row_num} ({email}) : nouveau collaborateur incomplet "
                    f"(champs requis manquants : {', '.join(missing)})."
                )
                continue

            db.execute(
                """
                INSERT INTO employees (
                    first_name, last_name, email, job_title, department,
                    agency, extension, phone, whatsapp_number, personnal_phone, is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    filled_fields["first_name"],
                    filled_fields["last_name"],
                    email,
                    filled_fields["job_title"],
                    filled_fields["department"],
                    filled_fields.get("agency"),
                    filled_fields.get("extension"),
                    filled_fields.get("phone"),
                    filled_fields.get("whatsapp_number"),
                    filled_fields.get("personnal_phone"),
                ),
            )
            created_count += 1

    db.commit()

    return jsonify({
        "message": (
            f"Import terminé : {updated_count} fiche(s) mise(s) à jour, "
            f"{created_count} créée(s), {unchanged_count} inchangée(s)."
        ),
        "updated": updated_count,
        "created": created_count,
        "unchanged": unchanged_count,
        "errors": errors,
    })