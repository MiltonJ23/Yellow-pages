import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from app.db import get_db
from werkzeug.security import check_password_hash, generate_password_hash


def _row_to_dict(row) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def _clean_optional(value: Any) -> str | None:
    """Nettoie les chaînes optionnelles et convertit les chaînes vides en None."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


class EmployeeModel:
    # Champs autorisés lors d'une mise à jour (protège id, email, is_active, created_at)
    EDITABLE_FIELDS = {
        "first_name",
        "last_name",
        "extension",
        "phone",
        "personnal_phone",
        "agency",
        "whatsapp_number",
        "job_title",
        "department",
        "photo_filename",
        "is_active",
    }

    REQUIRED_FIELDS = {"first_name", "last_name", "email", "job_title", "department"}

    @staticmethod
    def list_employees(
            search: str | None = None,
            department: str | None = None,
            agency: str | None = None,
            active_only: bool = True,
            page: int | None = None,
            per_page: int = 12,
        ) -> tuple[list[dict[str, Any]], int]:
            """Retourne (liste_employes, nombre_total_correspondant)."""
            db = get_db()
            conditions: list[str] = []
            params: list[Any] = []

            if active_only:
                conditions.append("is_active = 1")

            if department:
                conditions.append("department = ?")
                params.append(department.strip())

            if agency:
                conditions.append("agency = ?")
                params.append(agency.strip())

            if search:
                term = f"%{search.strip()}%"
                conditions.append(
                    "("
                    "first_name LIKE ? OR "
                    "last_name LIKE ? OR "
                    "(first_name || ' ' || last_name) LIKE ? OR "
                    "(last_name || ' ' || first_name) LIKE ?"
                    ")"
                )
                params.extend([term, term, term, term])

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

            total_row = db.execute(
                f"SELECT COUNT(*) AS total FROM employees {where_clause}",
                params,
            ).fetchone()
            total = total_row["total"] if total_row else 0

            limit_clause = ""
            query_params = list(params)
            if page is not None and page >= 1:
                offset = (page - 1) * per_page
                limit_clause = "LIMIT ? OFFSET ?"
                query_params.extend([per_page, offset])

            query = f"""
                SELECT id, first_name, last_name, email, extension, phone,
                       personnal_phone, agency, whatsapp_number, job_title,
                       department, photo_filename, is_active
                FROM employees
                {where_clause}
                ORDER BY last_name ASC, first_name ASC
                {limit_clause}
            """
            rows = db.execute(query, query_params).fetchall()
            return [dict(r) for r in rows], total

    @staticmethod
    def list_all_for_export() -> list[dict[str, Any]]:
        """Retourne tous les employés (actifs et archivés) pour l'export Excel admin."""
        db = get_db()
        rows = db.execute(
            """
            SELECT email, first_name, last_name, job_title, department,
                   agency, phone, extension, personnal_phone,
                   whatsapp_number, is_active
            FROM employees
            ORDER BY last_name ASC, first_name ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    @classmethod
    def bulk_upsert_from_excel(cls, rows: list[dict[str, Any]]) -> dict[str, int]:
        """
        Met à jour les employés existants (correspondance par email)
        et insère les nouveaux en une seule transaction SQLite.
        """
        db = get_db()
        created_count = 0
        updated_count = 0

        for row in rows:
            email = row["email"].strip()
            existing = db.execute(
                "SELECT id FROM employees WHERE email = ?",
                (email,),
            ).fetchone()

            if existing is not None:
                db.execute(
                    """
                    UPDATE employees
                    SET first_name = ?,
                        last_name = ?,
                        job_title = ?,
                        department = ?,
                        agency = ?,
                        phone = ?,
                        extension = ?,
                        personnal_phone = ?,
                        whatsapp_number = ?,
                        is_active = ?
                    WHERE id = ?
                    """,
                    (
                        row["first_name"].strip(),
                        row["last_name"].strip(),
                        row["job_title"].strip(),
                        row["department"].strip(),
                        _clean_optional(row.get("agency")),
                        _clean_optional(row.get("phone")),
                        _clean_optional(row.get("extension")),
                        _clean_optional(row.get("personnal_phone")),
                        _clean_optional(row.get("whatsapp_number")),
                        int(row.get("is_active", 1)),
                        existing["id"],
                    ),
                )
                updated_count += 1
            else:
                db.execute(
                    """
                    INSERT INTO employees (
                        first_name, last_name, email, extension, phone,
                        personnal_phone, agency, whatsapp_number,
                        job_title, department, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["first_name"].strip(),
                        row["last_name"].strip(),
                        email,
                        _clean_optional(row.get("extension")),
                        _clean_optional(row.get("phone")),
                        _clean_optional(row.get("personnal_phone")),
                        _clean_optional(row.get("agency")),
                        _clean_optional(row.get("whatsapp_number")),
                        row["job_title"].strip(),
                        row["department"].strip(),
                        int(row.get("is_active", 1)),
                    ),
                )
                created_count += 1

        db.commit()
        return {"created": created_count, "updated": updated_count}

    @staticmethod
    def get_by_id(employee_id: int, include_inactive: bool = False) -> dict[str, Any] | None:
        db = get_db()
        where = "id = ?" if include_inactive else "id = ? AND is_active = 1"
        row = db.execute(f"SELECT * FROM employees WHERE {where}", (employee_id,)).fetchone()
        return _row_to_dict(row)

    @staticmethod
    def get_by_email(email: str) -> dict[str, Any] | None:
        db = get_db()
        row = db.execute(
            "SELECT * FROM employees WHERE email = ? AND is_active = 1",
            (email.strip(),),
        ).fetchone()
        return _row_to_dict(row)

    @staticmethod
    def get_departments() -> list[str]:
        db = get_db()
        rows = db.execute(
            """
            SELECT DISTINCT department
            FROM employees
            WHERE is_active = 1 AND department != ''
            ORDER BY department ASC
            """
        ).fetchall()
        return [r["department"] for r in rows]

    @staticmethod
    def get_agencies() -> list[str]:
        db = get_db()
        rows = db.execute(
            """
            SELECT DISTINCT agency
            FROM employees
            WHERE is_active = 1 AND agency IS NOT NULL AND agency != ''
            ORDER BY agency ASC
            """
        ).fetchall()
        return [r["agency"] for r in rows]

    @staticmethod
    def create(data: dict[str, Any]) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO employees (
                first_name, last_name, email, extension, phone,
                personnal_phone, agency, whatsapp_number,
                job_title, department, photo_filename
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["first_name"].strip(),
                data["last_name"].strip(),
                data["email"].strip(),
                _clean_optional(data.get("extension")),
                _clean_optional(data.get("phone")),
                _clean_optional(data.get("personnal_phone")),
                _clean_optional(data.get("agency")),
                _clean_optional(data.get("whatsapp_number")),
                data["job_title"].strip(),
                data["department"].strip(),
                _clean_optional(data.get("photo_filename")) or "default-avatar.png",
            ),
        )
        db.commit()
        return cursor.lastrowid

    @classmethod
    def update(cls, employee_id: int, data: dict[str, Any]) -> bool:
        updates: dict[str, Any] = {}

        for key, value in data.items():
            if key not in cls.EDITABLE_FIELDS:
                continue
            if key in cls.REQUIRED_FIELDS:
                cleaned = str(value).strip() if value is not None else ""
                if not cleaned:
                    continue  # Empêche de vider un champ obligatoire
                updates[key] = cleaned
            elif key == "photo_filename":
                updates[key] = _clean_optional(value) or "default-avatar.png"
            elif key == "is_active":
                          updates[key] = 1 if str(value).lower() in ("1", "true", "yes", "on") else 0
            else:
                updates[key] = _clean_optional(value)


        if not updates:
            return False

        set_clause = ", ".join(f"{col} = ?" for col in updates)
        values = list(updates.values()) + [employee_id]

        db = get_db()
        cursor = db.execute(
            f"UPDATE employees SET {set_clause} WHERE id = ? AND is_active = 1",
            values,
        )
        db.commit()
        return cursor.rowcount > 0

    @staticmethod
    def deactivate(employee_id: int) -> bool:
        db = get_db()
        cursor = db.execute(
            "UPDATE employees SET is_active = 0 WHERE id = ?",
            (employee_id,),
        )
        db.commit()
        return cursor.rowcount > 0


class OTPModel:
    @staticmethod
    def _hash_code(code: str) -> str:
        return hashlib.sha256(code.encode("utf-8")).hexdigest()

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @classmethod
    def create_otp(cls, employee_id: int, expiry_minutes: int = 10) -> str:
        """Génère un OTP à 6 chiffres, invalide les précédents et stocke son hash."""
        db = get_db()
        db.execute(
            "UPDATE otp_tokens SET used = 1 WHERE employee_id = ? AND used = 0",
            (employee_id,),
        )

        raw_code = f"{secrets.randbelow(1_000_000):06d}"
        otp_hash = cls._hash_code(raw_code)
        expires_at = (cls._utc_now() + timedelta(minutes=expiry_minutes)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        db.execute(
            """
            INSERT INTO otp_tokens (employee_id, otp_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (employee_id, otp_hash, expires_at),
        )
        db.commit()
        return raw_code

    @classmethod
    def verify_and_consume(
        cls, employee_id: int, submitted_code: str, max_attempts: int = 5
    ) -> tuple[bool, str]:
        """Vérifie le code soumis. Retourne (succès, message)."""
        db = get_db()
        row = db.execute(
            """
            SELECT id, otp_hash, expires_at, attempts
            FROM otp_tokens
            WHERE employee_id = ? AND used = 0
            ORDER BY id DESC LIMIT 1
            """,
            (employee_id,),
        ).fetchone()

        if row is None:
            return False, "Aucun code actif trouvé. Veuillez en demander un nouveau."

        expires_at = datetime.strptime(row["expires_at"], "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=timezone.utc
        )
        if cls._utc_now() > expires_at:
            db.execute("UPDATE otp_tokens SET used = 1 WHERE id = ?", (row["id"],))
            db.commit()
            return False, "Ce code a expiré."

        if row["attempts"] >= max_attempts:
            db.execute("UPDATE otp_tokens SET used = 1 WHERE id = ?", (row["id"],))
            db.commit()
            return False, "Trop de tentatives échouées. Demandez un nouveau code."

        if not secrets.compare_digest(row["otp_hash"], cls._hash_code(submitted_code.strip())):
            db.execute(
                "UPDATE otp_tokens SET attempts = attempts + 1 WHERE id = ?",
                (row["id"],),
            )
            db.commit()
            return False, "Code incorrect."

        db.execute("UPDATE otp_tokens SET used = 1 WHERE id = ?", (row["id"],))
        db.commit()
        return True, "Code vérifié."


class AdminModel:
    @staticmethod
    def verify_password(submitted_password: str) -> bool:
        """
        Vérifie le mot de passe admin stocké dans app_settings.
        Accepte un mot de passe saisi en clair directement en DB
        ainsi qu'un hash Werkzeug (pbkdf2/scrypt).
        """
        if not submitted_password:
            return False

        db = get_db()
        row = db.execute(
            "SELECT value FROM app_settings WHERE key = 'admin_password'"
        ).fetchone()

        if row is None or not row["value"]:
            return False

        stored = row["value"]
        if stored.startswith(("pbkdf2:", "scrypt:")):
            return check_password_hash(stored, submitted_password)

        return secrets.compare_digest(stored, submitted_password)

    @staticmethod
    def set_password(new_password: str, hashed: bool = True) -> None:
        db = get_db()
        value = generate_password_hash(new_password) if hashed else new_password
        db.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES ('admin_password', ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = datetime('now')
            """,
            (value,),
        )
        db.commit()