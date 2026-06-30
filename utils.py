"""
utils.py – Utility helpers
Marriage Bureau Management Software | Serenia Tech
"""

import os
import re
import csv
import uuid
import json
import zipfile
import io
from datetime import datetime, date
from flask import request, current_app
from PIL import Image
from database import query, execute, get_conn, get_setting


UPLOAD_ROOT = os.path.join(os.path.dirname(__file__), "uploads")
BACKUP_ROOT = os.path.join(os.path.dirname(__file__), "backups")
ALLOWED_IMG  = {"png", "jpg", "jpeg", "webp", "gif"}
ALLOWED_DOC  = {"pdf", "jpg", "jpeg", "png"}


# ── Profile ID ────────────────────────────────────────────────────

def generate_profile_id(gender: str) -> str:
    prefix = "CSS-G" if gender == "Male" else "CSS-B"
    year = datetime.now().strftime("%y")
    row = query(
        "SELECT profile_id FROM profiles WHERE profile_id LIKE ? ORDER BY id DESC LIMIT 1",
        (f"{prefix}-{year}-%",), one=True
    )
    if row:
        try:
            num = int(row["profile_id"].split("-")[-1]) + 1
        except Exception:
            num = 1
    else:
        num = 1
    return f"{prefix}-{year}-{num:04d}"


# ── File helpers ──────────────────────────────────────────────────

def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def allowed_img(filename): return _ext(filename) in ALLOWED_IMG
def allowed_doc(filename): return _ext(filename) in ALLOWED_DOC


def unique_filename(original: str) -> str:
    return f"{uuid.uuid4().hex}.{_ext(original)}"


def save_photo(file_storage, subfolder="photos") -> str:
    folder = os.path.join(UPLOAD_ROOT, subfolder)
    os.makedirs(folder, exist_ok=True)
    fname = unique_filename(file_storage.filename)
    path  = os.path.join(folder, fname)
    file_storage.save(path)
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")
            img.thumbnail((1200, 1200), Image.LANCZOS)
            img.save(path, optimize=True, quality=85)
    except Exception:
        pass
    return fname


def save_doc(file_storage, subfolder="documents") -> str:
    folder = os.path.join(UPLOAD_ROOT, subfolder)
    os.makedirs(folder, exist_ok=True)
    fname = unique_filename(file_storage.filename)
    file_storage.save(os.path.join(folder, fname))
    return fname


def delete_file(filename, subfolder):
    if not filename:
        return
    path = os.path.join(UPLOAD_ROOT, subfolder, filename)
    if os.path.exists(path):
        os.remove(path)


# ── Sanitize ──────────────────────────────────────────────────────

def sanitize(val) -> str:
    if val is None:
        return ""
    # strip HTML tags
    val = re.sub(r"<[^>]+>", "", str(val))
    return val.strip()


# ── Height conversion ─────────────────────────────────────────────

def cm_to_ft(cm) -> str:
    if not cm:
        return ""
    total_in = float(cm) / 2.54
    ft = int(total_in // 12)
    inch = round(total_in % 12)
    return f"{ft}'{inch}\""


# ── Age from DOB ──────────────────────────────────────────────────

def calc_age(birth_date_str, birth_year=None):
    try:
        bd = datetime.strptime(birth_date_str, "%Y-%m-%d").date()
        today = date.today()
        return today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
    except Exception:
        if birth_year:
            try:
                return date.today().year - int(birth_year)
            except Exception:
                pass
    return None


# ── Audit log ─────────────────────────────────────────────────────

def log_action(user_id, action, entity_type=None, entity_id=None, description=None):
    try:
        ip  = request.remote_addr if request else None
        ua  = request.user_agent.string[:300] if request and request.user_agent else None
        execute(
            "INSERT INTO audit_logs(user_id,action,entity_type,entity_id,description,ip_address,user_agent) "
            "VALUES(?,?,?,?,?,?,?)",
            (user_id, action, entity_type, entity_id, description, ip, ua)
        )
    except Exception:
        pass


# ── Duplicate detection ───────────────────────────────────────────

def detect_duplicates(first_name, last_name, mobile, birth_date_str, exclude_id=None):
    results = []
    params_base = []
    # By name + dob
    if birth_date_str:
        rows = query(
            "SELECT id,profile_id,first_name,last_name FROM profiles "
            "WHERE is_deleted=0 AND LOWER(first_name)=LOWER(?) AND LOWER(last_name)=LOWER(?) AND birth_date=?",
            (first_name, last_name, birth_date_str)
        )
        results.extend(rows)
    # By mobile
    if mobile:
        rows = query(
            "SELECT id,profile_id,first_name,last_name FROM profiles "
            "WHERE is_deleted=0 AND (mobile=? OR mobile2=?)",
            (mobile, mobile)
        )
        results.extend(rows)
    # Deduplicate & exclude self
    seen, out = set(), []
    for r in results:
        if r["id"] not in seen and (exclude_id is None or r["id"] != exclude_id):
            seen.add(r["id"])
            out.append(r)
    return out


# ── Pagination ────────────────────────────────────────────────────

def paginate(rows, total, page, per_page=20):
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "items":       rows,
        "rows":        rows,
        "page":        page,
        "per_page":    per_page,
        "total":       total,
        "total_pages": total_pages,
        "has_prev":    page > 1,
        "has_next":    page < total_pages,
        "prev_num":    page - 1,
        "next_num":    page + 1,
    }


# ── Backup ────────────────────────────────────────────────────────

def create_backup(backup_type="manual", created_by=None, notes=""):
    os.makedirs(BACKUP_ROOT, exist_ok=True)
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"backup_{backup_type}_{ts}.zip"
    path = os.path.join(BACKUP_ROOT, name)
    db_path = os.path.join(os.path.dirname(__file__), "database")
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(db_path):
                for f in files:
                    fp = os.path.join(root, f)
                    zf.write(fp, os.path.relpath(fp, os.path.dirname(__file__)))
            for root, _, files in os.walk(UPLOAD_ROOT):
                for f in files:
                    fp = os.path.join(root, f)
                    zf.write(fp, os.path.relpath(fp, os.path.dirname(__file__)))
        size = os.path.getsize(path)
        execute(
            "INSERT INTO backup_records(filename,size_bytes,backup_type,created_by,notes) VALUES(?,?,?,?,?)",
            (name, size, backup_type, created_by, notes)
        )
        return name, None
    except Exception as e:
        return None, str(e)
