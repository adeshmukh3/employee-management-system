import re

import pytest

from app import app, get_db, init_db


@pytest.fixture
def client(tmp_path):
    app.config.update(TESTING=True, DATABASE=str(tmp_path / "test.db"))
    with app.app_context():
        init_db()
    return app.test_client()


def post(client, url, **data):
    page = client.get("/login", follow_redirects=True).get_data(as_text=True)
    data["csrf_token"] = re.search(r'name="csrf_token" value="(\w+)"',
                                   page).group(1)
    return client.post(url, data=data, follow_redirects=True)


def register(client, email="asha@example.com"):
    return post(client, "/register", name="Asha", email=email,
                department="IT", password="password123",
                confirm_password="password123")


def login(client, email="asha@example.com"):
    return post(client, "/login", email=email, password="password123")


def make_admin(client):
    register(client, "admin@example.com")
    with app.app_context():
        get_db().execute("UPDATE employees SET role = 'admin' "
                         "WHERE email = 'admin@example.com'")
        get_db().commit()


def test_register_login_and_duplicate(client):
    assert b"Registration successful" in register(client).data
    assert b"already registered" in register(client).data
    assert b"This month" in login(client).data


def test_employee_attendance(client):
    register(client)
    login(client)
    assert b"Checked in" in post(client, "/attendance/check-in").data
    assert b"already recorded" in post(client, "/attendance/check-in").data
    assert b"Checked out" in post(client, "/attendance/check-out").data
    assert b"Present" in client.get("/attendance").data


def test_employee_cannot_use_admin_features(client):
    register(client)
    login(client)
    assert client.get("/employees").status_code == 403
    assert post(client, "/salary", employee_id=1).status_code == 403
    assert client.get("/employees/99/edit").status_code == 403


def test_admin_search_update_attendance_salary(client):
    register(client)
    make_admin(client)
    login(client, "admin@example.com")
    assert b"asha@example.com" in client.get("/employees?q=IT").data
    assert b"No employees found" in client.get("/employees?q=zzz").data
    response = post(client, "/employees/1/edit", name="Asha Rao",
                    email="asha@example.com", department="HR",
                    is_active="on")
    assert b"Asha Rao" in response.data
    response = post(client, "/attendance/mark", employee_id=1,
                    work_date="2025-01-10", status="Leave")
    assert b"Attendance saved" in response.data
    response = post(client, "/salary", employee_id=1, month="2025-01",
                    basic=30000, allowances=5000, deductions=2000)
    assert "₹33000" in response.get_data(as_text=True)


def test_deactivated_employee_cannot_login(client):
    register(client)
    make_admin(client)
    login(client, "admin@example.com")
    post(client, "/employees/1/edit", name="Asha", email="asha@example.com")
    post(client, "/logout")
    assert b"Wrong email or password" in login(client).data


def test_post_without_csrf_token_is_rejected(client):
    assert client.post("/login", data={}).status_code == 400
