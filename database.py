"""
database.py – SQLite3 database layer
Marriage Bureau Management Software
Citylight Sindhi Samaj, Surat | Serenia Tech
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "database", "bureau.db")


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    with get_conn() as conn:
        conn.executescript("""
-- ── Users ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    email         TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name     TEXT,
    phone         TEXT,
    role          TEXT DEFAULT 'staff',
    is_active     INTEGER DEFAULT 1,
    last_login    TEXT,
    created_at    TEXT DEFAULT (datetime('now'))
);

-- ── Profiles ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS profiles (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id              TEXT UNIQUE NOT NULL,
    gender                  TEXT NOT NULL,
    status                  TEXT DEFAULT 'active',
    approval_status         TEXT DEFAULT 'pending',
    is_verified             INTEGER DEFAULT 0,
    is_deleted              INTEGER DEFAULT 0,
    deleted_at              TEXT,

    first_name              TEXT NOT NULL,
    last_name               TEXT NOT NULL,
    birth_date              TEXT,
    birth_time              TEXT,
    birth_place             TEXT,
    birth_year              INTEGER,
    marital_status          TEXT DEFAULT 'Never Married',
    complexion              TEXT,
    blood_group             TEXT,
    height_cm               REAL,
    weight_kg               REAL,
    disability              TEXT,
    diet                    TEXT,
    smoking                 TEXT DEFAULT 'No',
    drinking                TEXT DEFAULT 'No',
    languages               TEXT,
    hobbies                 TEXT,
    about_me                TEXT,

    religion                TEXT DEFAULT 'Hindu',
    caste                   TEXT DEFAULT 'Sindhi',
    sub_caste               TEXT,
    gotra                   TEXT,
    rashi                   TEXT,
    nakshatra               TEXT,
    manglik                 TEXT DEFAULT 'No',
    horoscope_match_req     INTEGER DEFAULT 0,
    horoscope_file          TEXT,

    education               TEXT,
    education_detail        TEXT,
    institution             TEXT,
    occupation              TEXT,
    occupation_detail       TEXT,
    employer                TEXT,
    annual_income           TEXT,
    business_type           TEXT,
    business_location       TEXT,

    mobile                  TEXT,
    mobile2                 TEXT,
    email                   TEXT,
    whatsapp                TEXT,
    address                 TEXT,
    city                    TEXT,
    state                   TEXT,
    pincode                 TEXT,
    country                 TEXT DEFAULT 'India',
    native_place            TEXT,

    father_name             TEXT,
    father_occupation       TEXT,
    mother_name             TEXT,
    mother_occupation       TEXT,
    brothers                INTEGER DEFAULT 0,
    brothers_married        INTEGER DEFAULT 0,
    sisters                 INTEGER DEFAULT 0,
    sisters_married         INTEGER DEFAULT 0,
    family_type             TEXT,
    family_status           TEXT,
    family_values           TEXT,

    expected_age_min        INTEGER,
    expected_age_max        INTEGER,
    expected_height_min     REAL,
    expected_height_max     REAL,
    expected_education      TEXT,
    expected_occupation     TEXT,
    expected_income         TEXT,
    expected_city           TEXT,
    expected_caste          TEXT,
    partner_expectations    TEXT,

    profile_photo           TEXT,
    biodata_image           TEXT,
    notes                   TEXT,

    registration_date       TEXT DEFAULT (date('now')),
    expiry_date             TEXT,
    created_at              TEXT DEFAULT (datetime('now')),
    updated_at              TEXT DEFAULT (datetime('now')),
    approved_at             TEXT,
    approved_by             INTEGER REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_profiles_gender      ON profiles(gender);
CREATE INDEX IF NOT EXISTS idx_profiles_status      ON profiles(status);
CREATE INDEX IF NOT EXISTS idx_profiles_approval    ON profiles(approval_status);
CREATE INDEX IF NOT EXISTS idx_profiles_deleted     ON profiles(is_deleted);
CREATE INDEX IF NOT EXISTS idx_profiles_city        ON profiles(city);

-- ── Profile Photos ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS profile_photos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    filename    TEXT NOT NULL,
    is_primary  INTEGER DEFAULT 0,
    caption     TEXT,
    uploaded_at TEXT DEFAULT (datetime('now'))
);

-- ── Profile Documents ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS profile_documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id    INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    filename      TEXT NOT NULL,
    doc_type      TEXT DEFAULT 'other',
    original_name TEXT,
    uploaded_at   TEXT DEFAULT (datetime('now'))
);

-- ── Shortlist ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS shortlists (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    profile_id  INTEGER NOT NULL REFERENCES profiles(id),
    notes       TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    UNIQUE(user_id, profile_id)
);

-- ── Audit Logs ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users(id),
    action      TEXT NOT NULL,
    entity_type TEXT,
    entity_id   INTEGER,
    description TEXT,
    ip_address  TEXT,
    user_agent  TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- ── Bureau Settings ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS bureau_settings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    key        TEXT UNIQUE NOT NULL,
    value      TEXT,
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ── Backup Records ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS backup_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT,
    size_bytes  INTEGER,
    backup_type TEXT DEFAULT 'manual',
    created_by  INTEGER REFERENCES users(id),
    created_at  TEXT DEFAULT (datetime('now')),
    notes       TEXT
);

-- ── Matches ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS matches (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    groom_id        INTEGER REFERENCES profiles(id),
    bride_id        INTEGER REFERENCES profiles(id),
    status          TEXT DEFAULT 'suggested',
    notes           TEXT,
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT DEFAULT (datetime('now'))
);
""")


def query(sql, params=(), one=False):
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        if one:
            row = cur.fetchone()
            return dict(row) if row else None
        return [dict(r) for r in cur.fetchall()]


def execute(sql, params=()):
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def get_setting(key, default=""):
    row = query("SELECT value FROM bureau_settings WHERE key=?", (key,), one=True)
    return row["value"] if row else default


def set_setting(key, value):
    execute(
        "INSERT INTO bureau_settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')",
        (key, value)
    )


def migrate_kundli_mulank():
    """Add kundli and mulank columns if not existing."""
    with get_conn() as conn:
        existing = [row[1] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()]
        new_cols = {
            "mulank":              "INTEGER",
            "bhagyank":            "INTEGER",
            "kundli_guna":         "INTEGER",
            "kundli_dosha":        "TEXT",
            "kundli_notes":        "TEXT",
            "kundli_file":         "TEXT",
            "nadi":                "TEXT",
            "varna":               "TEXT",
            "vashya":              "TEXT",
            "tara":                "TEXT",
            "yoni":                "TEXT",
            "graha_maitri":        "TEXT",
            "gana":                "TEXT",
            "bhakoot":             "TEXT",
            "biodata_layout":      "TEXT DEFAULT 'classic'",
            "biodata_sections":    "TEXT",
            "profile_views":       "INTEGER DEFAULT 0",
            "compatibility_score": "REAL DEFAULT 0",
        }
        for col, dtype in new_cols.items():
            if col not in existing:
                conn.execute(f"ALTER TABLE profiles ADD COLUMN {col} {dtype}")
        conn.commit()

    # Create kundli matches table
    with get_conn() as conn:
        conn.executescript("""
CREATE TABLE IF NOT EXISTS kundli_matches (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profile1_id     INTEGER NOT NULL REFERENCES profiles(id),
    profile2_id     INTEGER NOT NULL REFERENCES profiles(id),
    guna_score      INTEGER DEFAULT 0,
    nadi_dosha      INTEGER DEFAULT 0,
    bhakoot_dosha   INTEGER DEFAULT 0,
    gana_dosha      INTEGER DEFAULT 0,
    compatibility   REAL DEFAULT 0,
    notes           TEXT,
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT DEFAULT (datetime('now')),
    UNIQUE(profile1_id, profile2_id)
);
CREATE TABLE IF NOT EXISTS profile_notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id),
    user_id    INTEGER REFERENCES users(id),
    note       TEXT NOT NULL,
    note_type  TEXT DEFAULT 'general',
    created_at TEXT DEFAULT (datetime('now'))
);
""")
