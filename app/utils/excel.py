from io import BytesIO
from typing import Any
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from werkzeug.datastructures import FileStorage


class ExcelImportError(Exception):
    """Levée lorsque le fichier Excel est invalide ou illisible."""


# Ordre des colonnes du template Excel ('email' en 1re colonne sert d'identifiant unique)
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
    ("is_active", "is_active", 12),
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

REQUIRED_FIELDS = {"email", "first_name", "last_name", "job_title", "department"}


def _normalize_cell_value(value: Any) -> str | None:
    """Convertit proprement les cellules Excel (y compris les numéros lus comme float)."""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    text = str(value).strip()
    return text if text else None


def generate_employees_template(employees: list[dict[str, Any]]) -> BytesIO:
    """
    Génère un classeur .xlsx contenant les en-têtes attendus et les employés actuels
    afin que l'admin puisse modifier les lignes en masse et réimporter le fichier.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Employes"

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    # Ligne 1 : en-têtes
    for col_idx, (_, label, _width) in enumerate(EXCEL_COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "B2"  # Fige la ligne d'en-tête et la colonne email

    # Lignes suivantes : données actuelles de la base
    for row_idx, emp in enumerate(employees, start=2):
        for col_idx, (field_key, _, _) in enumerate(EXCEL_COLUMNS, start=1):
            val = emp.get(field_key, "")
            cell = ws.cell(row=row_idx, column=col_idx, value="" if val is None else val)
            if isinstance(val, str):
                cell.data_type = "s"

    # Ajustement automatique de la largeur des colonnes
    for col_idx, (_, label, _width) in enumerate(EXCEL_COLUMNS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = len(label)
        for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx, values_only=True):
            if row[0] is not None:
                max_len = max(max_len, len(str(row[0])))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 42)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def parse_employees_excel(file_storage: FileStorage | None) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Lit et valide un fichier .xlsx uploadé par l'admin.
    Retourne (lignes_valides, liste_erreurs_par_ligne).
    """
    if file_storage is None or not file_storage.filename:
        raise ExcelImportError("Aucun fichier Excel fourni.")

    if not file_storage.filename.lower().endswith(".xlsx"):
        raise ExcelImportError("Format invalide. Veuillez importer un fichier .xlsx.")

    try:
        file_storage.stream.seek(0)
        wb = load_workbook(file_storage.stream, data_only=True)
    except Exception as exc:
        raise ExcelImportError("Impossible de lire le fichier Excel (fichier corrompu ou protégé).") from exc

    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    header_row = next(rows_iter, None)
    if not header_row:
        raise ExcelImportError("Le fichier Excel est vide.")

    # Mappe chaque colonne trouvée vers son nom technique (accepte le libellé ou la clé brute)
    label_to_key = {label.lower(): key for key, label, _ in EXCEL_COLUMNS}
    key_to_key = {key.lower(): key for key, _, _width in EXCEL_COLUMNS}

    col_mapping: dict[int, str] = {}
    for idx, raw_header in enumerate(header_row):
        if raw_header is None:
            continue
        cleaned = str(raw_header).strip().lower()
        if cleaned in label_to_key:
            col_mapping[idx] = label_to_key[cleaned]
        elif cleaned in key_to_key:
            col_mapping[idx] = key_to_key[cleaned]

    missing_headers = REQUIRED_FIELDS - set(col_mapping.values())
    if missing_headers:
        raise ExcelImportError(
            f"Colonnes obligatoires manquantes dans le fichier : {', '.join(sorted(missing_headers))}"
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for line_num, row in enumerate(rows_iter, start=2):
        # Ignore les lignes totalement vides
        if all(cell is None or str(cell).strip() == "" for cell in row):
            continue

        record: dict[str, Any] = {}
        for col_idx, field_key in col_mapping.items():
            val = row[col_idx] if col_idx < len(row) else None
            record[field_key] = _normalize_cell_value(val)

        # Vérifie les champs obligatoires
        missing_vals = [f for f in REQUIRED_FIELDS if not record.get(f)]
        if missing_vals:
            errors.append(f"Ligne {line_num} ignorée : champs manquants ({', '.join(missing_vals)}).")
            continue

        # Normalise le statut actif (1 par défaut si laissé vide)
        raw_active = record.get("is_active")
        if raw_active is None:
            record["is_active"] = 1
        elif str(raw_active).lower() in ("1", "true", "oui", "yes", "actif"):
            record["is_active"] = 1
        elif str(raw_active).lower() in ("0", "false", "non", "no", "inactif"):
            record["is_active"] = 0
        else:
            errors.append(f"Ligne {line_num} ({record['email']}) : valeur 'Actif' invalide ({raw_active}).")
            continue

        valid_rows.append(record)

    return valid_rows, errors