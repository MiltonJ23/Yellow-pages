CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL COLLATE NOCASE,
    last_name TEXT NOT NULL COLLATE NOCASE,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    extension TEXT, -- this one to keep the fixed phone number
    phone TEXT, -- this one to keep the professional phone number
    personnal_phone TEXT, -- this one to keep the personnal phone number
    agency TEXT,
    whatsapp_number TEXT,
    job_title TEXT NOT NULL COLLATE NOCASE,
    department TEXT NOT NULL COLLATE NOCASE,
    photo_filename TEXT NOT NULL DEFAULT 'default-avatar.png',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS otp_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    otp_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
     used INTEGER NOT NULL DEFAULT 0 CHECK (used IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );


CREATE TABLE IF NOT EXISTS app_settings (
     key TEXT PRIMARY KEY,
     value TEXT NOT NULL,
     updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

-- Mot de passe admin par défaut (à modifier directement dans la base SQLite)
INSERT OR IGNORE INTO app_settings (key, value)
VALUES ('admin_password', 'admin1234');

CREATE INDEX IF NOT EXISTS idx_otp_employee ON otp_tokens (employee_id, used);

-- Indexes for fast alphabetical sorting, department filters, and active lookups
CREATE INDEX IF NOT EXISTS idx_employees_name ON employees (last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_employees_department ON employees (department);
CREATE INDEX IF NOT EXISTS idx_employees_agency ON employees (agency);

-- Keep updated_at current automatically on edits
CREATE TRIGGER IF NOT EXISTS trg_employees_updated_at
AFTER UPDATE ON employees
                            FOR EACH ROW
                            WHEN OLD.updated_at = NEW.updated_at
BEGIN
UPDATE employees
SET updated_at = datetime('now')
WHERE id = OLD.id;
END;