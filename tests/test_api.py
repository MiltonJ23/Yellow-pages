from io import BytesIO
from unittest.mock import patch

import pytest
from openpyxl import Workbook, load_workbook
from PIL import Image
from werkzeug.security import check_password_hash

from app import create_app
from app.config import TestingConfig
from app.db import get_db, init_db
from app.models import EmployeeModel
from app.routes.api import _generate_edit_token


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-only-secret")
    monkeypatch.delenv("ADMIN_BOOTSTRAP_PASSWORD", raising=False)
    monkeypatch.setattr(TestingConfig, "DATABASE_PATH", str(tmp_path / "employees.db"))
    monkeypatch.setattr(TestingConfig, "UPLOAD_FOLDER", str(tmp_path / "photos"))
    monkeypatch.setattr(TestingConfig, "DEFAULT_AVATAR", "test-avatar.png")
    app = create_app("testing")
    with app.app_context():
        init_db()
    return app


@pytest.fixture
def clients(app, monkeypatch):
    password = "temporary-test-admin"
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", password)
    assert app.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
    admin = app.test_client()
    response = admin.post("/api/admin/login", json={"password": password})
    assert response.status_code == 200
    assert "SameSite=Strict" in response.headers["Set-Cookie"]
    return app.test_client(), admin


@pytest.mark.parametrize("secret", [None, "", "  "])
def test_secret_is_required(monkeypatch, secret):
    if secret is None:
        monkeypatch.delenv("SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("SECRET_KEY", secret)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")


def test_admin_login_requires_bootstrapped_hash(app, monkeypatch):
    client = app.test_client()
    password = "temporary-test-admin"

    def login(value):
        return client.post("/api/admin/login", json={"password": value})

    assert login(password).status_code == 401
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO app_settings (key, value) VALUES ('admin_password', ?)", (password,))
        db.commit()
    assert login(password).status_code == 401

    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", password)
    assert app.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", "replacement")
    assert app.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
    with app.app_context():
        stored = get_db().execute("SELECT value FROM app_settings WHERE key = 'admin_password'").fetchone()[0]
    assert stored != password and check_password_hash(stored, password)
    assert login("replacement").status_code == 401
    assert login(password).status_code == 200


def employee_data(email):
    return dict(first_name="Sam", last_name="Test", email=email,
                job_title="Analyst", department="Testing")


def photo():
    data = BytesIO()
    Image.new("RGB", (2, 2)).save(data, "PNG")
    data.seek(0)
    return data, "photo.png"


def test_photo_ownership_and_archived_updates(app, clients):
    public, admin = clients
    other = public.post("/api/employees", data={
        **employee_data("other@example.test"), "photo": photo(),
    }).json["employee"]
    created = public.post("/api/employees", json={
        **employee_data("employee@example.test"), "photo_filename": other["photo_filename"],
    })
    assert created.status_code == 201
    employee = created.json["employee"]
    assert employee["photo_filename"] == "test-avatar.png"
    route = f"/api/employees/{employee['id']}"
    assert public.patch(route, json={"first_name": "Changed"}).status_code == 403
    with app.app_context():
        token = _generate_edit_token(employee["id"])
    headers = {"X-Edit-Token": token}
    response = public.patch(route, headers=headers, json={
        "photo_filename": other["photo_filename"], "is_active": 0,
    })
    assert response.json["employee"]["photo_filename"] == "test-avatar.png"
    assert response.json["employee"]["is_active"] == 1

    assert admin.patch(route, json={"is_active": 0}).json["employee"]["is_active"] == 0
    assert public.get(route).status_code == 404
    assert public.patch(route, headers=headers, json={"first_name": "Changed"}).status_code == 404

    response = admin.patch(route, data={"first_name": "Updated", "photo": photo()})
    assert response.status_code == 200
    updated = response.json["employee"]
    assert (updated["first_name"], updated["is_active"]) == ("Updated", 0)
    assert admin.get(updated["photo_url"]).status_code == 200

    with patch.object(EmployeeModel, "update", return_value=False):
        assert admin.patch(route, data={"photo": photo()}).status_code == 409
        assert admin.get(updated["photo_url"]).status_code == 200

    response = admin.patch(route, json={
        "remove_photo": True, "photo_filename": other["photo_filename"],
    })
    assert response.json["employee"]["photo_filename"] == "test-avatar.png"
    assert admin.get(updated["photo_url"]).status_code == 404
    assert admin.get(other["photo_url"]).status_code == 200


def test_missing_post_update_lookup_does_not_delete_committed_photo(app, clients):
    _, admin = clients
    employee = admin.post("/api/employees", json=employee_data("sam@example.test")).json["employee"]
    route = f"/api/employees/{employee['id']}"
    with patch.object(EmployeeModel, "get_by_id", side_effect=[employee, None]):
        assert admin.patch(route, data={"photo": photo()}).status_code == 404
    with app.app_context():
        updated = EmployeeModel.get_by_id(employee["id"])
    assert updated["photo_filename"] != "test-avatar.png"
    assert admin.get(f"/data/{updated['photo_filename']}").status_code == 200


def workbook_file(rows):
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    data = BytesIO()
    workbook.save(data)
    data.seek(0)
    return data, "employees.xlsx"


def test_admin_workbook_export_and_import(clients):
    public, admin = clients
    assert public.get("/api/admin/template").status_code == 401
    assert public.post("/api/admin/import").status_code == 401
    assert admin.post("/api/admin/import", data={"file": (BytesIO(b"bad"), "bad.xlsx")}).status_code == 400
    assert admin.post("/api/admin/import", data={"file": workbook_file([["first_name"]])}).status_code == 400

    response = admin.post("/api/admin/import", data={"file": workbook_file([
        ["email", "first_name", "last_name", "department", "job_title"],
        ["active@example.test", "Sam", "Active", "Testing", "Analyst"],
        ["archived@example.test", "Sam", "Archived", "Testing", "Analyst"],
    ])})
    assert response.status_code == 200
    assert response.json["created"] == 2
    employees = admin.get("/api/admin/employees").json["employees"]
    archived = next(emp for emp in employees if emp["email"] == "archived@example.test")
    response = admin.patch(
        f"/api/employees/{archived['id']}", json={"is_active": 0, "first_name": "=1+1"}
    )
    assert response.status_code == 200

    export = admin.get("/api/admin/template")
    assert export.status_code == 200
    sheet = load_workbook(BytesIO(export.data)).active
    rows = list(sheet.values)
    assert rows[0][0] == "email"
    assert rows[0][-1] == "is_active"
    assert {row[0]: row[-1] for row in rows[1:]} == {
        "active@example.test": 1, "archived@example.test": 0,
    }
    assert sheet["B3"].value == "=1+1" and sheet["B3"].data_type == "s"
