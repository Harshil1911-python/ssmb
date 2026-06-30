"""
app.py – Marriage Bureau Management Software
Citylight Sindhi Samaj, Surat | Developed by Serenia Tech

Single-file Flask application using:
  • Python built-in sqlite3  (no SQLAlchemy)
  • Native session management (no Flask-Login)
  • Standard hashlib for passwords (no bcrypt)
  • ReportLab + Pillow (already installed)
  • pandas + openpyxl  (already installed)
"""

import os, io, csv, json, zipfile, secrets
from datetime import datetime, date
from flask import (
    Flask, render_template, redirect, url_for, flash,
    request, session, g, send_file, jsonify, abort, send_from_directory
)

from database  import init_db, query, execute, get_setting, set_setting, DB_PATH
from auth_helpers import (
    hash_password, check_password, get_current_user,
    is_authenticated, is_admin, is_super_admin,
    login_required, admin_required, super_admin_required
)
from utils import (
    generate_profile_id, save_photo, save_doc, delete_file,
    sanitize, cm_to_ft, calc_age, log_action,
    detect_duplicates, paginate, create_backup,
    allowed_img, allowed_doc, UPLOAD_ROOT, BACKUP_ROOT
)
from pdf_generator import generate_biodata_pdf
from kundli import (calc_mulank, calc_bhagyank, calc_ashtakoot,
                    find_kundli_matches, mulank_compatibility,
                    MULANK_TRAITS, NAKSHATRA_DATA)
from database import migrate_kundli_mulank

# ── App factory ────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB

# ── Bootstrap ──────────────────────────────────────────────────────
with app.app_context():
    init_db()
    try:
        migrate_kundli_mulank()
    except Exception as _mig_err:
        print(f'[WARN] kundli migration skipped: {_mig_err}')

    # Seed super-admin
    if not query("SELECT id FROM users WHERE role='super_admin' LIMIT 1", one=True):
        execute(
            "INSERT INTO users(username,email,password_hash,full_name,role) VALUES(?,?,?,?,?)",
            ("superadmin",
             os.environ.get("ADMIN_EMAIL", "admin@citylightsindhisamaj.org"),
             hash_password(os.environ.get("ADMIN_PASSWORD", "Admin@123456")),
             "Super Admin", "super_admin")
        )

    # Default bureau settings
    defaults = {
        "bureau_name":    os.environ.get("BUREAU_NAME",    "Citylight Sindhi Samaj"),
        "bureau_city":    os.environ.get("BUREAU_CITY",    "Surat"),
        "bureau_phone":   os.environ.get("BUREAU_PHONE",   "+91-XXXXXXXXXX"),
        "bureau_email":   os.environ.get("BUREAU_EMAIL",   "info@citylightsindhisamaj.org"),
        "bureau_address": os.environ.get("BUREAU_ADDRESS", "Citylight Area, Surat, Gujarat"),
        "bureau_tagline": "Connecting Hearts, Building Families",
        "primary_color":  "#c0392b",
        "bureau_logo":    "",
    }
    for k, v in defaults.items():
        if not query("SELECT id FROM bureau_settings WHERE key=?", (k,), one=True):
            execute("INSERT INTO bureau_settings(key,value) VALUES(?,?)", (k, v))


# ── Context processor ──────────────────────────────────────────────
@app.context_processor
def inject_globals():
    u = get_current_user()
    pending_count = 0
    if u:
        row = query("SELECT COUNT(*) as c FROM profiles WHERE approval_status='pending' AND is_deleted=0", one=True)
        pending_count = row["c"] if row else 0
    import secrets as _sec
    return {
        "current_user":   u,
        "csrf_token":     lambda: _sec.token_hex(16),
        "bureau_name":    get_setting("bureau_name",    "Citylight Sindhi Samaj"),
        "bureau_city":    get_setting("bureau_city",    "Surat"),
        "bureau_phone":   get_setting("bureau_phone",   ""),
        "bureau_email":   get_setting("bureau_email",   ""),
        "bureau_address": get_setting("bureau_address", "Surat, Gujarat"),
        "bureau_tagline": get_setting("bureau_tagline", "Connecting Hearts, Building Families"),
        "bureau_logo":    get_setting("bureau_logo",    ""),
        "primary_color":  get_setting("primary_color",  "#c0392b"),
        "pending_count":  pending_count,
        "current_year":   datetime.now().year,
        "cm_to_ft":       cm_to_ft,
        "calc_age":       calc_age,
    }


# ── Template filters ───────────────────────────────────────────────
@app.template_filter("datefmt")
def datefmt(val, fmt="%d %b %Y"):
    if not val:
        return "—"
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(val)[:19], f).strftime(fmt)
        except Exception:
            pass
    return str(val)


# ── Serve uploads (auth-gated) ─────────────────────────────────────
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    if not is_authenticated():
        abort(403)
    return send_from_directory(UPLOAD_ROOT, filename)


# ══════════════════════════════════════════════════════════════════
#  AUTH ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route("/login", methods=["GET", "POST"])
def auth_login():
    if is_authenticated():
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = query(
            "SELECT * FROM users WHERE (username=? OR email=?) AND is_active=1",
            (username, username), one=True
        )
        if user and check_password(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = bool(request.form.get("remember"))
            execute("UPDATE users SET last_login=datetime('now') WHERE id=?", (user["id"],))
            log_action(user["id"], "login", "user", user["id"], f"{user['username']} logged in")
            flash(f"Welcome back, {user['full_name'] or user['username']}!", "success")
            return redirect(request.args.get("next") or url_for("admin_dashboard"))
        flash("Invalid username or password.", "danger")

    return render_template("auth/login.html")


@app.route("/logout")
def auth_logout():
    u = get_current_user()
    if u:
        log_action(u["id"], "logout", "user", u["id"])
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("auth_login"))


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def auth_change_password():
    u = get_current_user()
    if request.method == "POST":
        curr = request.form.get("current_password", "")
        new  = request.form.get("new_password", "")
        conf = request.form.get("confirm_password", "")
        if not check_password(u["password_hash"], curr):
            flash("Current password is incorrect.", "danger")
        elif len(new) < 8:
            flash("New password must be at least 8 characters.", "danger")
        elif new != conf:
            flash("Passwords do not match.", "danger")
        else:
            execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), u["id"]))
            log_action(u["id"], "change_password", "user", u["id"])
            flash("Password changed successfully.", "success")
            return redirect(url_for("admin_dashboard"))
    return render_template("auth/change_password.html")


# ══════════════════════════════════════════════════════════════════
#  PUBLIC ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route("/")
def public_index():
    return render_template("public/index.html")


@app.route("/register", methods=["GET", "POST"])
def public_register():
    if request.method == "POST":
        f = request.form
        first_name = sanitize(f.get("first_name", ""))
        last_name  = sanitize(f.get("last_name",  ""))
        mobile     = sanitize(f.get("mobile",     ""))
        gender     = sanitize(f.get("gender",     "Male"))

        if not first_name or not last_name or not mobile:
            flash("First name, last name, and mobile are required.", "danger")
            return redirect(request.url)

        birth_date = sanitize(f.get("birth_date", "")) or None

        dups = detect_duplicates(first_name, last_name, mobile, birth_date)
        if dups:
            flash("⚠️ A profile with similar details may already exist. We'll verify before activation.", "warning")

        pid = generate_profile_id(gender)
        profile_id = execute(
            """INSERT INTO profiles(
                profile_id,gender,first_name,last_name,birth_date,birth_time,birth_place,birth_year,
                marital_status,religion,caste,sub_caste,gotra,rashi,nakshatra,manglik,
                education,education_detail,institution,occupation,occupation_detail,employer,annual_income,
                mobile,mobile2,email,whatsapp,address,city,state,pincode,country,native_place,
                father_name,father_occupation,mother_name,mother_occupation,
                brothers,brothers_married,sisters,sisters_married,family_type,family_values,
                height_cm,weight_kg,blood_group,complexion,diet,about_me,
                expected_age_min,expected_age_max,expected_education,expected_city,partner_expectations,
                approval_status,status)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (pid, gender, first_name, last_name, birth_date,
             sanitize(f.get("birth_time")), sanitize(f.get("birth_place")),
             f.get("birth_year", type=int),
             sanitize(f.get("marital_status","Never Married")),
             sanitize(f.get("religion","Hindu")), sanitize(f.get("caste","Sindhi")),
             sanitize(f.get("sub_caste")), sanitize(f.get("gotra")),
             sanitize(f.get("rashi")), sanitize(f.get("nakshatra")),
             sanitize(f.get("manglik","No")),
             sanitize(f.get("education")), sanitize(f.get("education_detail")),
             sanitize(f.get("institution")),
             sanitize(f.get("occupation")), sanitize(f.get("occupation_detail")),
             sanitize(f.get("employer")), sanitize(f.get("annual_income")),
             mobile, sanitize(f.get("mobile2")),
             sanitize(f.get("email")), sanitize(f.get("whatsapp")),
             sanitize(f.get("address")), sanitize(f.get("city")),
             sanitize(f.get("state")), sanitize(f.get("pincode")),
             sanitize(f.get("country","India")), sanitize(f.get("native_place")),
             sanitize(f.get("father_name")), sanitize(f.get("father_occupation")),
             sanitize(f.get("mother_name")), sanitize(f.get("mother_occupation")),
             f.get("brothers",0,type=int), f.get("brothers_married",0,type=int),
             f.get("sisters",0,type=int), f.get("sisters_married",0,type=int),
             sanitize(f.get("family_type")), sanitize(f.get("family_values")),
             f.get("height_cm",type=float), f.get("weight_kg",type=float),
             sanitize(f.get("blood_group")), sanitize(f.get("complexion")),
             sanitize(f.get("diet")), sanitize(f.get("about_me")),
             f.get("expected_age_min",type=int), f.get("expected_age_max",type=int),
             sanitize(f.get("expected_education")), sanitize(f.get("expected_city")),
             sanitize(f.get("partner_expectations")),
             "pending", "inactive")
        )

        # Profile photo
        photo = request.files.get("profile_photo")
        if photo and photo.filename and allowed_img(photo.filename):
            fname = save_photo(photo, "photos")
            execute("UPDATE profiles SET profile_photo=? WHERE id=?", (fname, profile_id))

        # Documents
        for doc in request.files.getlist("documents"):
            if doc and doc.filename and allowed_doc(doc.filename):
                fname = save_doc(doc, "documents")
                execute(
                    "INSERT INTO profile_documents(profile_id,filename,doc_type,original_name) VALUES(?,?,?,?)",
                    (profile_id, fname, "other", doc.filename[:255])
                )

        log_action(None, "public_register", "profile", profile_id, f"{pid} submitted")
        flash(f"✅ Registration successful! Your Profile ID is <strong>{pid}</strong>. We'll contact you after review.", "success")
        return redirect(url_for("public_success", pid=pid))

    return render_template("public/register.html")


@app.route("/register/success")
def public_success():
    return render_template("public/register_success.html", pid=request.args.get("pid",""))


# ══════════════════════════════════════════════════════════════════
#  ADMIN – DASHBOARD
# ══════════════════════════════════════════════════════════════════

@app.route("/admin")
@app.route("/admin/dashboard")
@login_required
def admin_dashboard():
    stats = {
        "total":   query("SELECT COUNT(*) c FROM profiles WHERE is_deleted=0", one=True)["c"],
        "grooms":  query("SELECT COUNT(*) c FROM profiles WHERE gender='Male'   AND is_deleted=0 AND approval_status='approved'", one=True)["c"],
        "brides":  query("SELECT COUNT(*) c FROM profiles WHERE gender='Female' AND is_deleted=0 AND approval_status='approved'", one=True)["c"],
        "pending": query("SELECT COUNT(*) c FROM profiles WHERE approval_status='pending' AND is_deleted=0", one=True)["c"],
        "matched": query("SELECT COUNT(*) c FROM profiles WHERE status='matched' AND is_deleted=0", one=True)["c"],
        "active":  query("SELECT COUNT(*) c FROM profiles WHERE status='active' AND approval_status='approved' AND is_deleted=0", one=True)["c"],
    }
    recent  = query("SELECT * FROM profiles WHERE is_deleted=0 ORDER BY created_at DESC LIMIT 8")
    logs    = query("SELECT l.*,u.username FROM audit_logs l LEFT JOIN users u ON l.user_id=u.id ORDER BY l.created_at DESC LIMIT 10")
    monthly = query(
        "SELECT strftime('%Y-%m',created_at) m, COUNT(*) c FROM profiles "
        "WHERE is_deleted=0 GROUP BY m ORDER BY m DESC LIMIT 6"
    )
    monthly_json = json.dumps([{"month": r["m"], "count": r["c"]} for r in reversed(monthly)])
    return render_template("admin/dashboard.html", stats=stats, recent=recent,
                           logs=logs, monthly_json=monthly_json)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – PROFILES LIST
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles")
@login_required
def admin_profiles():
    page     = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    f        = request.args

    where, params = ["is_deleted=0"], []

    if f.get("gender"):     where.append("gender=?");             params.append(f["gender"])
    if f.get("status"):     where.append("status=?");             params.append(f["status"])
    if f.get("approval"):   where.append("approval_status=?");    params.append(f["approval"])
    if f.get("marital"):    where.append("marital_status=?");     params.append(f["marital"])
    if f.get("city"):       where.append("city LIKE ?");          params.append(f"%{f['city']}%")
    if f.get("caste"):      where.append("caste LIKE ?");         params.append(f"%{f['caste']}%")
    if f.get("education"):  where.append("education LIKE ?");     params.append(f"%{f['education']}%")
    if f.get("occupation"): where.append("occupation LIKE ?");    params.append(f"%{f['occupation']}%")
    if f.get("income"):     where.append("annual_income LIKE ?"); params.append(f"%{f['income']}%")

    if f.get("age_min"):
        max_year = date.today().year - int(f["age_min"])
        where.append("(substr(birth_date,1,4) <= ? OR birth_year <= ?)")
        params.extend([str(max_year), max_year])
    if f.get("age_max"):
        min_year = date.today().year - int(f["age_max"])
        where.append("(substr(birth_date,1,4) >= ? OR birth_year >= ?)")
        params.extend([str(min_year), min_year])

    if f.get("height_min"): where.append("height_cm >= ?"); params.append(float(f["height_min"]))
    if f.get("height_max"): where.append("height_cm <= ?"); params.append(float(f["height_max"]))

    if f.get("search"):
        term = f"%{f['search']}%"
        where.append("(first_name LIKE ? OR last_name LIKE ? OR profile_id LIKE ? OR mobile LIKE ? OR city LIKE ? OR email LIKE ?)")
        params.extend([term]*6)

    where_sql = " AND ".join(where)
    total     = query(f"SELECT COUNT(*) c FROM profiles WHERE {where_sql}", params, one=True)["c"]
    offset    = (page - 1) * per_page
    profiles  = query(f"SELECT * FROM profiles WHERE {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                      params + [per_page, offset])

    # Attach age & height
    for p in profiles:
        p["age"]       = calc_age(p.get("birth_date"), p.get("birth_year"))
        p["height_ft"] = cm_to_ft(p.get("height_cm"))

    pagination = paginate(profiles, total, page, per_page)
    return render_template("admin/profiles.html", pagination=pagination, filters=f)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – ADD / EDIT PROFILE
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/add", methods=["GET", "POST"])
@login_required
@admin_required
def admin_add_profile():
    if request.method == "POST":
        return _save_profile(None)
    return render_template("admin/profile_form.html", profile=None, edit=False)


@app.route("/admin/profiles/<int:pid>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def admin_edit_profile(pid):
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile:
        abort(404)
    if request.method == "POST":
        return _save_profile(profile)
    profile["age"]       = calc_age(profile.get("birth_date"), profile.get("birth_year"))
    profile["height_ft"] = cm_to_ft(profile.get("height_cm"))
    return render_template("admin/profile_form.html", profile=profile, edit=True)


def _save_profile(existing):
    f      = request.form
    is_new = existing is None
    u      = get_current_user()
    gender = sanitize(f.get("gender", "Male"))

    birth_date = sanitize(f.get("birth_date", "")) or None
    mobile     = sanitize(f.get("mobile", ""))

    if is_new:
        dups = detect_duplicates(sanitize(f.get("first_name","")), sanitize(f.get("last_name","")), mobile, birth_date)
        if dups:
            flash(f"⚠️ Possible duplicate(s): {', '.join(d['profile_id'] for d in dups)}. Profile saved – please verify.", "warning")

    fields = {
        "gender": gender,
        "first_name": sanitize(f.get("first_name","")),
        "last_name":  sanitize(f.get("last_name","")),
        "birth_date": birth_date,
        "birth_time": sanitize(f.get("birth_time","")),
        "birth_place": sanitize(f.get("birth_place","")),
        "birth_year": f.get("birth_year", type=int),
        "marital_status": sanitize(f.get("marital_status","Never Married")),
        "complexion": sanitize(f.get("complexion","")),
        "blood_group": sanitize(f.get("blood_group","")),
        "height_cm": f.get("height_cm", type=float),
        "weight_kg": f.get("weight_kg", type=float),
        "disability": sanitize(f.get("disability","")),
        "diet": sanitize(f.get("diet","")),
        "smoking": sanitize(f.get("smoking","No")),
        "drinking": sanitize(f.get("drinking","No")),
        "languages": sanitize(f.get("languages","")),
        "hobbies": sanitize(f.get("hobbies","")),
        "about_me": sanitize(f.get("about_me","")),
        "religion": sanitize(f.get("religion","Hindu")),
        "caste": sanitize(f.get("caste","Sindhi")),
        "sub_caste": sanitize(f.get("sub_caste","")),
        "gotra": sanitize(f.get("gotra","")),
        "rashi": sanitize(f.get("rashi","")),
        "nakshatra": sanitize(f.get("nakshatra","")),
        "manglik": sanitize(f.get("manglik","No")),
        "horoscope_match_req": 1 if f.get("horoscope_match_req") else 0,
        "education": sanitize(f.get("education","")),
        "education_detail": sanitize(f.get("education_detail","")),
        "institution": sanitize(f.get("institution","")),
        "occupation": sanitize(f.get("occupation","")),
        "occupation_detail": sanitize(f.get("occupation_detail","")),
        "employer": sanitize(f.get("employer","")),
        "annual_income": sanitize(f.get("annual_income","")),
        "business_type": sanitize(f.get("business_type","")),
        "business_location": sanitize(f.get("business_location","")),
        "mobile": mobile,
        "mobile2": sanitize(f.get("mobile2","")),
        "email": sanitize(f.get("email","")),
        "whatsapp": sanitize(f.get("whatsapp","")),
        "address": sanitize(f.get("address","")),
        "city": sanitize(f.get("city","")),
        "state": sanitize(f.get("state","")),
        "pincode": sanitize(f.get("pincode","")),
        "country": sanitize(f.get("country","India")),
        "native_place": sanitize(f.get("native_place","")),
        "father_name": sanitize(f.get("father_name","")),
        "father_occupation": sanitize(f.get("father_occupation","")),
        "mother_name": sanitize(f.get("mother_name","")),
        "mother_occupation": sanitize(f.get("mother_occupation","")),
        "brothers": f.get("brothers",0,type=int),
        "brothers_married": f.get("brothers_married",0,type=int),
        "sisters": f.get("sisters",0,type=int),
        "sisters_married": f.get("sisters_married",0,type=int),
        "family_type": sanitize(f.get("family_type","")),
        "family_status": sanitize(f.get("family_status","")),
        "family_values": sanitize(f.get("family_values","")),
        "expected_age_min": f.get("expected_age_min",type=int),
        "expected_age_max": f.get("expected_age_max",type=int),
        "expected_height_min": f.get("expected_height_min",type=float),
        "expected_height_max": f.get("expected_height_max",type=float),
        "expected_education": sanitize(f.get("expected_education","")),
        "expected_occupation": sanitize(f.get("expected_occupation","")),
        "expected_income": sanitize(f.get("expected_income","")),
        "expected_city": sanitize(f.get("expected_city","")),
        "expected_caste": sanitize(f.get("expected_caste","")),
        "partner_expectations": sanitize(f.get("partner_expectations","")),
        "status": sanitize(f.get("status","active")),
        "approval_status": sanitize(f.get("approval_status","approved")),
        "is_verified": 1 if f.get("is_verified") else 0,
        "notes": sanitize(f.get("notes","")),
        "expiry_date": sanitize(f.get("expiry_date","")) or None,
    }

    if is_new:
        fields["profile_id"] = generate_profile_id(gender)
        cols   = ", ".join(fields.keys())
        placeholders = ", ".join("?" * len(fields))
        row_id = execute(f"INSERT INTO profiles({cols}) VALUES({placeholders})", list(fields.values()))
        action = "create_profile"
    else:
        row_id = existing["id"]
        fields["updated_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        set_clause = ", ".join(f"{k}=?" for k in fields)
        execute(f"UPDATE profiles SET {set_clause} WHERE id=?", list(fields.values()) + [row_id])
        action = "edit_profile"

    # Profile photo
    photo = request.files.get("profile_photo")
    if photo and photo.filename and allowed_img(photo.filename):
        if existing and existing.get("profile_photo"):
            delete_file(existing["profile_photo"], "photos")
        fname = save_photo(photo, "photos")
        execute("UPDATE profiles SET profile_photo=? WHERE id=?", (fname, row_id))

    # Biodata image (custom PNG)
    bio_img = request.files.get("biodata_image")
    if bio_img and bio_img.filename and allowed_img(bio_img.filename):
        if existing and existing.get("biodata_image"):
            delete_file(existing["biodata_image"], "biodata")
        fname = save_photo(bio_img, "biodata")
        execute("UPDATE profiles SET biodata_image=? WHERE id=?", (fname, row_id))

    # Extra photos
    for ep in request.files.getlist("extra_photos"):
        if ep and ep.filename and allowed_img(ep.filename):
            fname = save_photo(ep, "photos")
            execute("INSERT INTO profile_photos(profile_id,filename) VALUES(?,?)", (row_id, fname))

    # Documents
    doc_types = request.form.getlist("doc_types")
    for i, df in enumerate(request.files.getlist("documents")):
        if df and df.filename and allowed_doc(df.filename):
            fname = save_doc(df, "documents")
            dt = doc_types[i] if i < len(doc_types) else "other"
            execute("INSERT INTO profile_documents(profile_id,filename,doc_type,original_name) VALUES(?,?,?,?)",
                    (row_id, fname, dt, df.filename[:255]))

    pid_str = fields.get("profile_id") or (existing["profile_id"] if existing else "")
    log_action(u["id"], action, "profile", row_id, f"{pid_str}")
    flash(f"Profile {'created' if is_new else 'updated'} successfully: {pid_str}", "success")
    return redirect(url_for("admin_view_profile", pid=row_id))


# ══════════════════════════════════════════════════════════════════
#  ADMIN – VIEW PROFILE
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>")
@login_required
def admin_view_profile(pid):
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile:
        abort(404)
    profile["age"]       = calc_age(profile.get("birth_date"), profile.get("birth_year"))
    profile["height_ft"] = cm_to_ft(profile.get("height_cm"))
    photos    = query("SELECT * FROM profile_photos WHERE profile_id=?", (pid,))
    documents = query("SELECT * FROM profile_documents WHERE profile_id=?", (pid,))
    u = get_current_user()
    shortlisted = bool(query("SELECT id FROM shortlists WHERE user_id=? AND profile_id=?",
                             (u["id"], pid), one=True))
    return render_template("admin/profile_view.html",
                           profile=profile, photos=photos,
                           documents=documents, shortlisted=shortlisted)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – DELETE / RESTORE / APPROVE
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>/delete", methods=["POST"])
@login_required
@admin_required
def admin_delete_profile(pid):
    p = query("SELECT profile_id FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not p: abort(404)
    execute("UPDATE profiles SET is_deleted=1, deleted_at=datetime('now'), status='deleted' WHERE id=?", (pid,))
    log_action(get_current_user()["id"], "delete_profile", "profile", pid, p["profile_id"])
    flash(f"Profile {p['profile_id']} moved to recycle bin.", "warning")
    return redirect(url_for("admin_profiles"))


@app.route("/admin/profiles/<int:pid>/restore", methods=["POST"])
@login_required
@admin_required
def admin_restore_profile(pid):
    p = query("SELECT profile_id FROM profiles WHERE id=? AND is_deleted=1", (pid,), one=True)
    if not p: abort(404)
    execute("UPDATE profiles SET is_deleted=0, deleted_at=NULL, status='active' WHERE id=?", (pid,))
    log_action(get_current_user()["id"], "restore_profile", "profile", pid, p["profile_id"])
    flash(f"Profile {p['profile_id']} restored.", "success")
    return redirect(url_for("admin_recycle_bin"))


@app.route("/admin/profiles/<int:pid>/approve", methods=["POST"])
@login_required
@admin_required
def admin_approve_profile(pid):
    p = query("SELECT profile_id FROM profiles WHERE id=?", (pid,), one=True)
    if not p: abort(404)
    u = get_current_user()
    execute("UPDATE profiles SET approval_status='approved', status='active', approved_at=datetime('now'), approved_by=? WHERE id=?",
            (u["id"], pid))
    log_action(u["id"], "approve_profile", "profile", pid, p["profile_id"])
    flash(f"Profile {p['profile_id']} approved.", "success")
    return redirect(request.referrer or url_for("admin_profiles"))


@app.route("/admin/profiles/<int:pid>/reject", methods=["POST"])
@login_required
@admin_required
def admin_reject_profile(pid):
    p = query("SELECT profile_id FROM profiles WHERE id=?", (pid,), one=True)
    if not p: abort(404)
    execute("UPDATE profiles SET approval_status='rejected', status='inactive' WHERE id=?", (pid,))
    log_action(get_current_user()["id"], "reject_profile", "profile", pid, p["profile_id"])
    flash(f"Profile {p['profile_id']} rejected.", "warning")
    return redirect(request.referrer or url_for("admin_profiles"))


# ══════════════════════════════════════════════════════════════════
#  ADMIN – RECYCLE BIN
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/recycle-bin")
@login_required
@admin_required
def admin_recycle_bin():
    profiles = query("SELECT * FROM profiles WHERE is_deleted=1 ORDER BY deleted_at DESC")
    return render_template("admin/recycle_bin.html", profiles=profiles)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – PDF BIODATA
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>/biodata.pdf")
@login_required
def admin_biodata_pdf(pid):
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile: abort(404)
    pdf_bytes = generate_biodata_pdf(profile)
    log_action(get_current_user()["id"], "download_biodata", "profile", pid, profile["profile_id"])
    return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf",
                     as_attachment=True, download_name=f"biodata_{profile['profile_id']}.pdf")


# ══════════════════════════════════════════════════════════════════
#  ADMIN – BIODATA IMAGE (custom PNG viewer)
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>/biodata-image")
@login_required
def admin_biodata_image(pid):
    profile = query("SELECT biodata_image FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile or not profile["biodata_image"]: abort(404)
    path = os.path.join(UPLOAD_ROOT, "biodata", profile["biodata_image"])
    if not os.path.exists(path): abort(404)
    return send_file(path)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – SHORTLIST
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>/shortlist", methods=["POST"])
@login_required
def admin_toggle_shortlist(pid):
    u  = get_current_user()
    ex = query("SELECT id FROM shortlists WHERE user_id=? AND profile_id=?", (u["id"], pid), one=True)
    if ex:
        execute("DELETE FROM shortlists WHERE user_id=? AND profile_id=?", (u["id"], pid))
        return jsonify({"status": "removed"})
    execute("INSERT OR IGNORE INTO shortlists(user_id,profile_id) VALUES(?,?)", (u["id"], pid))
    return jsonify({"status": "added"})


@app.route("/admin/shortlist")
@login_required
def admin_shortlist():
    u     = get_current_user()
    items = query(
        "SELECT p.*, s.created_at AS sl_date FROM shortlists s "
        "JOIN profiles p ON s.profile_id=p.id "
        "WHERE s.user_id=? ORDER BY s.created_at DESC", (u["id"],)
    )
    for p in items:
        p["age"]       = calc_age(p.get("birth_date"), p.get("birth_year"))
        p["height_ft"] = cm_to_ft(p.get("height_cm"))
    return render_template("admin/shortlist.html", items=items)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – MATCH SUGGESTIONS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/profiles/<int:pid>/matches")
@login_required
def admin_matches(pid):
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile: abort(404)
    profile["age"] = calc_age(profile.get("birth_date"), profile.get("birth_year"))

    opposite = "Female" if profile["gender"] == "Male" else "Male"
    where, params = ["gender=?", "is_deleted=0", "approval_status='approved'", "status='active'", "id!=?"], [opposite, pid]

    if profile.get("expected_age_min") and profile.get("expected_age_max"):
        max_yr = date.today().year - profile["expected_age_min"]
        min_yr = date.today().year - profile["expected_age_max"]
        where.append("(substr(birth_date,1,4) BETWEEN ? AND ? OR birth_year BETWEEN ? AND ?)")
        params.extend([str(min_yr), str(max_yr), min_yr, max_yr])

    if profile.get("expected_caste"):
        where.append("caste LIKE ?"); params.append(f"%{profile['expected_caste']}%")
    if profile.get("expected_city"):
        where.append("city LIKE ?");  params.append(f"%{profile['expected_city']}%")

    matches = query(f"SELECT * FROM profiles WHERE {' AND '.join(where)} LIMIT 60", params)
    for m in matches:
        m["age"]       = calc_age(m.get("birth_date"), m.get("birth_year"))
        m["height_ft"] = cm_to_ft(m.get("height_cm"))

    return render_template("admin/matches.html", profile=profile, matches=matches)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – PHOTOS / DOCS DELETE
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/photos/<int:photo_id>/delete", methods=["POST"])
@login_required
@admin_required
def admin_delete_photo(photo_id):
    photo = query("SELECT * FROM profile_photos WHERE id=?", (photo_id,), one=True)
    if not photo: abort(404)
    delete_file(photo["filename"], "photos")
    execute("DELETE FROM profile_photos WHERE id=?", (photo_id,))
    return jsonify({"status": "deleted"})


# ══════════════════════════════════════════════════════════════════
#  ADMIN – PENDING APPROVALS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/pending")
@login_required
@admin_required
def admin_pending():
    profiles = query("SELECT * FROM profiles WHERE approval_status='pending' AND is_deleted=0 ORDER BY created_at DESC")
    for p in profiles:
        p["age"] = calc_age(p.get("birth_date"), p.get("birth_year"))
    return render_template("admin/pending.html", profiles=profiles)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – EXPORT CSV
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/export/csv")
@login_required
@admin_required
def admin_export_csv():
    profiles = query("SELECT * FROM profiles WHERE is_deleted=0 ORDER BY created_at DESC")
    si = io.StringIO()
    w  = csv.writer(si)
    headers = ["Profile ID","Gender","First Name","Last Name","Birth Date","Age",
               "Marital Status","Religion","Caste","Education","Occupation","Annual Income",
               "City","State","Mobile","Email","Father Name","Mother Name",
               "Height (cm)","Weight (kg)","Status","Approval","Registration Date"]
    w.writerow(headers)
    for p in profiles:
        w.writerow([
            p["profile_id"], p["gender"], p["first_name"], p["last_name"],
            p.get("birth_date",""), calc_age(p.get("birth_date"), p.get("birth_year")) or "",
            p.get("marital_status",""), p.get("religion",""), p.get("caste",""),
            p.get("education",""), p.get("occupation",""), p.get("annual_income",""),
            p.get("city",""), p.get("state",""), p.get("mobile",""), p.get("email",""),
            p.get("father_name",""), p.get("mother_name",""),
            p.get("height_cm",""), p.get("weight_kg",""),
            p.get("status",""), p.get("approval_status",""), p.get("registration_date","")
        ])
    buf = io.BytesIO(si.getvalue().encode("utf-8-sig"))
    log_action(get_current_user()["id"], "export_csv", None, None, "Bulk CSV export")
    return send_file(buf, mimetype="text/csv", as_attachment=True,
                     download_name=f"profiles_{datetime.now().strftime('%Y%m%d')}.csv")


# ══════════════════════════════════════════════════════════════════
#  ADMIN – IMPORT CSV
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/import/csv", methods=["GET", "POST"])
@login_required
@admin_required
def admin_import_csv():
    if request.method == "POST":
        f = request.files.get("csv_file")
        if not f or not f.filename.endswith(".csv"):
            flash("Please upload a valid .csv file.", "danger")
            return redirect(request.url)
        stream   = io.StringIO(f.stream.read().decode("utf-8-sig"))
        reader   = csv.DictReader(stream)
        imported, errors = 0, []
        for i, row in enumerate(reader, 2):
            try:
                g_val = row.get("Gender","Male").strip()
                fn    = row.get("First Name","").strip()
                if not fn:
                    errors.append(f"Row {i}: Missing First Name"); continue
                pid  = generate_profile_id(g_val)
                bd   = row.get("Birth Date","").strip()
                bdobj = None
                for fmt in ("%d/%m/%Y","%Y-%m-%d","%d-%m-%Y"):
                    try: bdobj = datetime.strptime(bd, fmt).strftime("%Y-%m-%d"); break
                    except Exception: pass
                h = None
                try: h = float(row.get("Height (cm)","").strip())
                except Exception: pass
                execute(
                    """INSERT INTO profiles(profile_id,gender,first_name,last_name,birth_date,
                       marital_status,religion,caste,education,occupation,annual_income,
                       city,state,mobile,email,father_name,mother_name,height_cm,
                       status,approval_status)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (pid, g_val, fn, row.get("Last Name","").strip(), bdobj,
                     row.get("Marital Status","Never Married").strip(),
                     row.get("Religion","Hindu").strip(), row.get("Caste","Sindhi").strip(),
                     row.get("Education","").strip(), row.get("Occupation","").strip(),
                     row.get("Annual Income","").strip(), row.get("City","").strip(),
                     row.get("State","").strip(), row.get("Mobile","").strip(),
                     row.get("Email","").strip(), row.get("Father Name","").strip(),
                     row.get("Mother Name","").strip(), h, "active","approved")
                )
                imported += 1
            except Exception as e:
                errors.append(f"Row {i}: {e}")
        log_action(get_current_user()["id"], "import_csv", None, None, f"Imported {imported}")
        flash(f"✅ Imported {imported} profiles.", "success")
        if errors:
            flash("⚠️ Errors: " + "; ".join(errors[:5]), "warning")
        return redirect(url_for("admin_profiles"))
    return render_template("admin/import_csv.html")


@app.route("/admin/import/template")
@login_required
def admin_csv_template():
    headers = ["Gender","First Name","Last Name","Birth Date","Marital Status",
               "Religion","Caste","Education","Occupation","Annual Income",
               "City","State","Mobile","Email","Father Name","Mother Name","Height (cm)"]
    si = io.StringIO()
    w  = csv.writer(si)
    w.writerow(headers)
    w.writerow(["Male","Ram","Sharma","01/01/1995","Never Married","Hindu","Sindhi",
                "B.Tech","Software Engineer","8-10 LPA","Surat","Gujarat",
                "9999999999","ram@example.com","Suresh Sharma","Sunita Sharma","175"])
    return send_file(io.BytesIO(si.getvalue().encode("utf-8-sig")), mimetype="text/csv",
                     as_attachment=True, download_name="import_template.csv")


# ══════════════════════════════════════════════════════════════════
#  ADMIN – USERS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/users")
@login_required
@super_admin_required
def admin_users():
    users = query("SELECT * FROM users ORDER BY created_at DESC")
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/add", methods=["GET","POST"])
@login_required
@super_admin_required
def admin_add_user():
    if request.method == "POST":
        f = request.form
        if query("SELECT id FROM users WHERE username=?", (f.get("username"),), one=True):
            flash("Username already exists.", "danger")
            return redirect(request.url)
        execute("INSERT INTO users(username,email,password_hash,full_name,phone,role) VALUES(?,?,?,?,?,?)",
                (sanitize(f.get("username")), sanitize(f.get("email")),
                 hash_password(f.get("password","")),
                 sanitize(f.get("full_name")), sanitize(f.get("phone")),
                 f.get("role","staff")))
        flash("User created.", "success")
        return redirect(url_for("admin_users"))
    return render_template("admin/user_form.html", user=None)


@app.route("/admin/users/<int:uid>/toggle", methods=["POST"])
@login_required
@super_admin_required
def admin_toggle_user(uid):
    u = get_current_user()
    if uid == u["id"]:
        return jsonify({"error": "Cannot deactivate yourself"}), 400
    row = query("SELECT is_active FROM users WHERE id=?", (uid,), one=True)
    if not row: abort(404)
    new_state = 0 if row["is_active"] else 1
    execute("UPDATE users SET is_active=? WHERE id=?", (new_state, uid))
    return jsonify({"status": "active" if new_state else "inactive"})


# ══════════════════════════════════════════════════════════════════
#  ADMIN – SETTINGS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/settings", methods=["GET","POST"])
@login_required
@super_admin_required
def admin_settings():
    if request.method == "POST":
        f = request.form
        for key in ["bureau_name","bureau_city","bureau_address","bureau_phone",
                    "bureau_email","bureau_tagline","primary_color"]:
            if f.get(key) is not None:
                set_setting(key, sanitize(f.get(key)))

        logo = request.files.get("bureau_logo")
        if logo and logo.filename and allowed_img(logo.filename):
            fname = save_photo(logo, "logos")
            set_setting("bureau_logo", fname)

        log_action(get_current_user()["id"], "update_settings")
        flash("Settings saved.", "success")
        return redirect(url_for("admin_settings"))
    return render_template("admin/settings.html")


# ══════════════════════════════════════════════════════════════════
#  ADMIN – BACKUPS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/backups")
@login_required
@admin_required
def admin_backups():
    records = query("SELECT b.*, u.username FROM backup_records b LEFT JOIN users u ON b.created_by=u.id ORDER BY b.created_at DESC")
    return render_template("admin/backups.html", records=records)


@app.route("/admin/backups/create", methods=["POST"])
@login_required
@admin_required
def admin_create_backup():
    u = get_current_user()
    fname, err = create_backup("manual", u["id"], request.form.get("notes",""))
    if err:
        flash(f"Backup failed: {err}", "danger")
    else:
        flash(f"Backup created: {fname}", "success")
    return redirect(url_for("admin_backups"))


@app.route("/admin/backups/<filename>/download")
@login_required
@admin_required
def admin_download_backup(filename):
    path = os.path.join(BACKUP_ROOT, filename)
    if not os.path.exists(path): abort(404)
    return send_file(path, as_attachment=True, download_name=filename)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – AUDIT LOGS
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/logs")
@login_required
@admin_required
def admin_logs():
    page  = request.args.get("page", 1, type=int)
    total = query("SELECT COUNT(*) c FROM audit_logs", one=True)["c"]
    offset = (page-1)*50
    logs  = query("SELECT l.*,u.username FROM audit_logs l LEFT JOIN users u ON l.user_id=u.id ORDER BY l.created_at DESC LIMIT 50 OFFSET ?", (offset,))
    pagination = paginate(logs, total, page, 50)
    return render_template("admin/audit_logs.html", logs=logs, pagination=pagination)


# ══════════════════════════════════════════════════════════════════
#  ADMIN – GLOBAL SEARCH (JSON)
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/search-json")
@login_required
def admin_search_json():
    q = request.args.get("q","").strip()
    if len(q) < 2:
        return jsonify([])
    like = f"%{q}%"
    rows = query(
        "SELECT id,profile_id,first_name,last_name,gender,city FROM profiles "
        "WHERE is_deleted=0 AND (first_name LIKE ? OR last_name LIKE ? OR profile_id LIKE ? OR mobile LIKE ?) LIMIT 10",
        (like,like,like,like)
    )
    return jsonify([{
        "id": r["id"], "profile_id": r["profile_id"],
        "name": f"{r['first_name']} {r['last_name']}",
        "gender": r["gender"], "city": r.get("city",""),
        "url": url_for("admin_view_profile", pid=r["id"])
    } for r in rows])


# ══════════════════════════════════════════════════════════════════
#  ERROR HANDLERS
# ══════════════════════════════════════════════════════════════════

@app.errorhandler(403)
def err_403(e): return render_template("errors/403.html"), 403

@app.errorhandler(404)
def err_404(e): return render_template("errors/404.html"), 404

@app.errorhandler(500)
def err_500(e): return render_template("errors/500.html"), 500


# ══════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)


# ══════════════════════════════════════════════════════════════════
#  KUNDLI & MULANK ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/kundli-matches")
@login_required
def admin_kundli_matches():
    """Show all profile pairs with kundli score >= threshold."""
    min_score = request.args.get("min_score", 18, type=int)
    gender    = request.args.get("gender", "Male")

    profiles = query(
        "SELECT * FROM profiles WHERE is_deleted=0 AND approval_status='approved' "
        "AND nakshatra IS NOT NULL AND nakshatra != '' AND gender=?", (gender,)
    )
    all_profiles = query(
        "SELECT * FROM profiles WHERE is_deleted=0 AND approval_status='approved' "
        "AND nakshatra IS NOT NULL AND nakshatra != ''"
    )

    pairs = []
    seen  = set()
    for p in profiles:
        for p2 in all_profiles:
            if p["id"] == p2["id"]: continue
            if p["gender"] == p2["gender"]: continue
            key = tuple(sorted([p["id"], p2["id"]]))
            if key in seen: continue
            seen.add(key)

            groom = p if p["gender"] == "Male" else p2
            bride  = p2 if p["gender"] == "Male" else p
            result = calc_ashtakoot(groom.get("nakshatra",""), bride.get("nakshatra",""))
            if result["total"] >= min_score:
                pairs.append({
                    "groom":   groom, "bride": bride,
                    "score":   result["total"], "out_of": 36,
                    "percent": result["percent"],
                    "verdict": result["verdict"],
                    "dosha":   result["dosha"],
                    "koots":   result["koots"],
                })

    pairs.sort(key=lambda x: x["score"], reverse=True)

    # Mulank pairs
    mulank_pairs = []
    done = set()
    boys  = query("SELECT * FROM profiles WHERE gender='Male'  AND is_deleted=0 AND birth_date IS NOT NULL")
    girls = query("SELECT * FROM profiles WHERE gender='Female' AND is_deleted=0 AND birth_date IS NOT NULL")
    for b in boys:
        for g in girls:
            m1 = calc_mulank(b.get("birth_date",""))
            m2 = calc_mulank(g.get("birth_date",""))
            if m1 and m2:
                compat = mulank_compatibility(m1, m2)
                if compat["score"] >= 65:
                    mulank_pairs.append({"boy": b, "girl": g, "m1": m1, "m2": m2, "compat": compat})

    mulank_pairs.sort(key=lambda x: x["compat"]["score"], reverse=True)

    return render_template("admin/kundli_matches.html",
                           pairs=pairs, mulank_pairs=mulank_pairs,
                           min_score=min_score, gender=gender,
                           total_kundli=len(pairs), total_mulank=len(mulank_pairs))


@app.route("/admin/profiles/<int:pid>/kundli")
@login_required
def admin_profile_kundli(pid):
    """Individual profile kundli analysis."""
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile: abort(404)

    profile["mulank"]   = calc_mulank(profile.get("birth_date",""))
    profile["bhagyank"] = calc_bhagyank(profile.get("birth_date",""))
    profile["age"]      = calc_age(profile.get("birth_date"), profile.get("birth_year"))

    mulank_info   = MULANK_TRAITS.get(profile["mulank"], {}) if profile["mulank"] else {}
    bhagyank_info = MULANK_TRAITS.get(profile["bhagyank"], {}) if profile["bhagyank"] else {}

    # Find kundli matches
    all_p = query("SELECT * FROM profiles WHERE is_deleted=0 AND approval_status='approved'")
    kundli_matches = find_kundli_matches(profile, all_p, min_score=18)
    for m in kundli_matches:
        m["age"]       = calc_age(m.get("birth_date"), m.get("birth_year"))
        m["height_ft"] = cm_to_ft(m.get("height_cm"))

    # Self kundli detail
    nak_data = NAKSHATRA_DATA.get(profile.get("nakshatra",""), {})

    return render_template("admin/profile_kundli.html",
                           profile=profile, mulank_info=mulank_info,
                           bhagyank_info=bhagyank_info, kundli_matches=kundli_matches,
                           nak_data=nak_data)


@app.route("/admin/kundli-compare")
@login_required
def admin_kundli_compare():
    """Compare two specific profiles."""
    pid1 = request.args.get("pid1", type=int)
    pid2 = request.args.get("pid2", type=int)
    profiles_list = query("SELECT id,profile_id,first_name,last_name,gender,nakshatra,birth_date FROM profiles WHERE is_deleted=0 ORDER BY gender,first_name")

    result = None
    p1 = p2 = None
    mulank_compat = None

    if pid1 and pid2:
        p1 = query("SELECT * FROM profiles WHERE id=?", (pid1,), one=True)
        p2 = query("SELECT * FROM profiles WHERE id=?", (pid2,), one=True)
        if p1 and p2:
            groom = p1 if p1["gender"] == "Male" else p2
            bride  = p2 if p1["gender"] == "Male" else p1
            result = calc_ashtakoot(groom.get("nakshatra",""), bride.get("nakshatra",""))
            m1 = calc_mulank(p1.get("birth_date",""))
            m2 = calc_mulank(p2.get("birth_date",""))
            mulank_compat = mulank_compatibility(m1 or 0, m2 or 0)
            p1["mulank"]   = m1
            p1["bhagyank"] = calc_bhagyank(p1.get("birth_date",""))
            p2["mulank"]   = m2
            p2["bhagyank"] = calc_bhagyank(p2.get("birth_date",""))
            p1["age"]      = calc_age(p1.get("birth_date"), p1.get("birth_year"))
            p2["age"]      = calc_age(p2.get("birth_date"), p2.get("birth_year"))

    return render_template("admin/kundli_compare.html",
                           profiles_list=profiles_list, p1=p1, p2=p2,
                           result=result, mulank_compat=mulank_compat,
                           pid1=pid1, pid2=pid2)


@app.route("/admin/profiles/<int:pid>/kundli-api")
@login_required
def admin_kundli_api(pid):
    """JSON endpoint for live kundli score."""
    pid2 = request.args.get("pid2", type=int)
    p1 = query("SELECT * FROM profiles WHERE id=?", (pid,), one=True)
    p2 = query("SELECT * FROM profiles WHERE id=?", (pid2,), one=True)
    if not p1 or not p2: return jsonify({"error": "Profile not found"}), 404

    groom = p1 if p1["gender"] == "Male" else p2
    bride  = p2 if p1["gender"] == "Male" else p1
    result = calc_ashtakoot(groom.get("nakshatra",""), bride.get("nakshatra",""))
    m1 = calc_mulank(p1.get("birth_date",""))
    m2 = calc_mulank(p2.get("birth_date",""))
    result["mulank_compat"] = mulank_compatibility(m1 or 0, m2 or 0)
    return jsonify(result)


# ══════════════════════════════════════════════════════════════════
#  BROWSE PROFILES ROUTE (new card-grid UI)
# ══════════════════════════════════════════════════════════════════

@app.route("/admin/browse")
@login_required
def admin_browse_profiles():
    from kundli import calc_mulank, calc_bhagyank, MULANK_TRAITS
    page     = request.args.get("page", 1, type=int)
    per_page = 24
    sort     = request.args.get("sort", "newest")
    f        = request.args

    where, params = ["is_deleted=0", "approval_status='approved'"], []

    if f.get("gender"):     where.append("gender=?");           params.append(f["gender"])
    if f.get("marital"):    where.append("marital_status=?");   params.append(f["marital"])
    if f.get("caste"):      where.append("caste=?");            params.append(f["caste"])
    if f.get("city"):       where.append("city LIKE ?");        params.append(f"%{f['city']}%")
    if f.get("education"):  where.append("education=?");        params.append(f["education"])
    if f.get("occupation"): where.append("occupation=?");       params.append(f["occupation"])
    if f.get("income"):     where.append("annual_income=?");    params.append(f["income"])
    if f.get("manglik"):    where.append("manglik=?");          params.append(f["manglik"])
    if f.get("rashi"):      where.append("rashi=?");            params.append(f["rashi"])
    if f.get("nakshatra"):  where.append("nakshatra=?");        params.append(f["nakshatra"])
    if f.get("verified"):   where.append("is_verified=1")
    if f.get("search"):
        term = f"%{f['search']}%"
        where.append("(first_name LIKE ? OR last_name LIKE ? OR profile_id LIKE ? OR mobile LIKE ? OR city LIKE ?)")
        params.extend([term]*5)
    if f.get("age_min"):
        max_yr = date.today().year - int(f["age_min"])
        where.append("(substr(birth_date,1,4) <= ? OR birth_year <= ?)")
        params.extend([str(max_yr), max_yr])
    if f.get("age_max"):
        min_yr = date.today().year - int(f["age_max"])
        where.append("(substr(birth_date,1,4) >= ? OR birth_year >= ?)")
        params.extend([str(min_yr), min_yr])
    if f.get("height_min"): where.append("height_cm >= ?"); params.append(float(f["height_min"]))
    if f.get("height_max"): where.append("height_cm <= ?"); params.append(float(f["height_max"]))
    if f.get("mulank"):
        # Filter by computed mulank - get all and filter in Python
        pass  # handled post-fetch below

    order_map = {
        "newest":    "created_at DESC",
        "oldest":    "created_at ASC",
        "age_asc":   "birth_date DESC",
        "age_desc":  "birth_date ASC",
        "height":    "height_cm DESC",
    }
    order = order_map.get(sort, "created_at DESC")
    where_sql = " AND ".join(where)

    total    = query(f"SELECT COUNT(*) c FROM profiles WHERE {where_sql}", params, one=True)["c"]
    offset   = (page - 1) * per_page
    profiles = query(f"SELECT * FROM profiles WHERE {where_sql} ORDER BY {order} LIMIT ? OFFSET ?",
                     params + [per_page, offset])

    # Augment with computed fields
    for p in profiles:
        p["age"]       = calc_age(p.get("birth_date"), p.get("birth_year"))
        p["height_ft"] = cm_to_ft(p.get("height_cm"))
        p["mulank"]    = calc_mulank(p.get("birth_date", ""))
        p["bhagyank"]  = calc_bhagyank(p.get("birth_date", ""))
        p["full_name"] = f"{p['first_name']} {p['last_name']}"

    # Mulank filter (post-fetch since it's computed)
    if f.get("mulank"):
        try:
            target_mulank = int(f["mulank"])
            profiles = [p for p in profiles if p.get("mulank") == target_mulank]
        except Exception:
            pass

    # Get unique castes for filter dropdown
    castes = [r["caste"] for r in query("SELECT DISTINCT caste FROM profiles WHERE is_deleted=0 AND caste IS NOT NULL AND caste!='' ORDER BY caste")]

    # Get user's shortlisted IDs
    u = get_current_user()
    sl_rows = query("SELECT profile_id FROM shortlists WHERE user_id=?", (u["id"],))
    shortlisted_ids = {r["profile_id"] for r in sl_rows}

    pagination = paginate(profiles, total, page, per_page)
    return render_template("admin/browse_profiles.html",
                           pagination=pagination, filters=f,
                           sort=sort, castes=castes,
                           shortlisted_ids=shortlisted_ids)


@app.route("/admin/profiles/<int:pid>/modal")
@login_required
def admin_profile_modal(pid):
    """AJAX endpoint: returns modal HTML for a profile."""
    from kundli import calc_mulank, calc_bhagyank, MULANK_TRAITS, NAKSHATRA_DATA
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile: abort(404)
    profile["age"]       = calc_age(profile.get("birth_date"), profile.get("birth_year"))
    profile["height_ft"] = cm_to_ft(profile.get("height_cm"))
    profile["mulank"]    = calc_mulank(profile.get("birth_date", ""))
    profile["bhagyank"]  = calc_bhagyank(profile.get("birth_date", ""))
    profile["full_name"] = f"{profile['first_name']} {profile['last_name']}"
    profile["mulank_info"]   = MULANK_TRAITS.get(profile["mulank"], {})
    profile["bhagyank_info"] = MULANK_TRAITS.get(profile["bhagyank"], {})

    photos    = query("SELECT * FROM profile_photos WHERE profile_id=?", (pid,))
    documents = query("SELECT * FROM profile_documents WHERE profile_id=?", (pid,))
    nak_data  = NAKSHATRA_DATA.get(profile.get("nakshatra", ""), {})

    # Track view count
    execute("UPDATE profiles SET profile_views = COALESCE(profile_views,0)+1 WHERE id=?", (pid,))

    return render_template("admin/profile_modal.html",
                           profile=profile, photos=photos,
                           documents=documents, nak_data=nak_data)


@app.route("/admin/profiles/<int:pid>/save-layout", methods=["POST"])
@login_required
def admin_save_biodata_layout(pid):
    """Save drag-drop biodata section order."""
    try:
        data = request.get_json()
        layout = json.dumps(data.get("layout", []))
        execute("UPDATE profiles SET biodata_sections=?, updated_at=datetime('now') WHERE id=?", (layout, pid))
        return jsonify({"status": "saved"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/admin/biodata-editor/<int:pid>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_biodata_editor(pid):
    """Drag-drop biodata layout editor."""
    profile = query("SELECT * FROM profiles WHERE id=? AND is_deleted=0", (pid,), one=True)
    if not profile: abort(404)

    if request.method == "POST":
        layout = request.form.get("layout", "")
        execute("UPDATE profiles SET biodata_sections=? WHERE id=?", (layout, pid))
        flash("Biodata layout saved.", "success")
        return redirect(url_for("admin_biodata_editor", pid=pid))

    profile["age"]       = calc_age(profile.get("birth_date"), profile.get("birth_year"))
    profile["height_ft"] = cm_to_ft(profile.get("height_cm"))

    # Default or saved section order
    default_sections = ["personal","religion","education","career","family","contact","expectations","about"]
    try:
        saved = json.loads(profile.get("biodata_sections") or "[]")
        sections = saved if saved else default_sections
    except Exception:
        sections = default_sections

    photos = query("SELECT * FROM profile_photos WHERE profile_id=?", (pid,))
    return render_template("admin/biodata_editor.html",
                           profile=profile, sections=sections,
                           photos=photos)
