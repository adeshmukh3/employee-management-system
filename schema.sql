CREATE TABLE IF NOT EXISTS employees (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    phone         TEXT    NOT NULL DEFAULT '',
    department    TEXT    NOT NULL DEFAULT '',
    designation   TEXT    NOT NULL DEFAULT '',
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'employee'
                  CHECK (role IN ('admin', 'employee')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attendance (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees (id),
    work_date   TEXT    NOT NULL,
    status      TEXT    NOT NULL
                CHECK (status IN ('Present', 'Absent', 'Half Day', 'Leave')),
    check_in    TEXT,
    check_out   TEXT,
    UNIQUE (employee_id, work_date)
);

CREATE TABLE IF NOT EXISTS salaries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees (id),
    month       TEXT    NOT NULL,
    basic       INTEGER NOT NULL CHECK (basic >= 0),
    allowances  INTEGER NOT NULL CHECK (allowances >= 0),
    deductions  INTEGER NOT NULL CHECK (deductions >= 0),
    UNIQUE (employee_id, month)
);
