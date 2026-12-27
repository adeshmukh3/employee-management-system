# Employee Management System

A role-based web app for managing employees, attendance and salary records.

**Tech stack:** Python, Flask, SQLite (SQL), HTML, CSS, pytest

## Features
| Employee | Admin (HR) |
|---|---|
| Register and log in | Log in |
| View and edit own contact details | View, search, update and deactivate employees |
| Check in and check out | Mark attendance (Present, Absent, Half Day, Leave) |
| View own attendance and salary | Add and update monthly salary records |

Interactive UI: dark mode, live clock, dashboard charts, instant search and show password.

Security: hashed passwords, CSRF protection, parameterized SQL queries and role-based access.

## Run it (Python 3.10 or newer)
Open a terminal inside this folder.

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
flask --app app create-admin   # asks for name, email, password
python app.py
```

Open http://127.0.0.1:5000. Log in as the admin, or use **Register** to create an employee.

## Run the tests
```bash
python -m pytest
```

## Project structure
- `app.py`: routes, validation, security
- `schema.sql`: tables (employees, attendance, salaries)
- `templates/`: HTML pages
- `static/style.css`: styling
- `test_app.py`: automated tests

## Possible improvements
MySQL or PostgreSQL, pagination, leave requests, salary slip PDF, login rate limiting, deployment.
