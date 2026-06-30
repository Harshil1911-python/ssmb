# 💍 Marriage Bureau Management Software
### Citylight Sindhi Samaj, Surat
**Developed by [Serenia Tech](https://www.sereniatech.com)**

---

## Overview

A complete, production-ready matrimonial bureau management system built with **Python Flask** and **SQLite**. No heavy dependencies — runs anywhere Python runs.

---

## Features

| Category | Features |
|----------|----------|
| **Profiles** | Add/Edit/Delete/Archive Bride & Groom profiles with 60+ fields |
| **Photos** | Multiple photo uploads, custom biodata image (PNG) viewer |
| **PDF Biodata** | Auto-generated branded PDF with watermark, logo, photo |
| **Search & Filter** | Age, gender, city, caste, education, income, height, marital status |
| **Match Suggestions** | Smart matching engine based on expectations |
| **Public Registration** | Rate-limited public form → Admin approval workflow |
| **Admin Panel** | Dashboard, CRUD, role-based access (Super Admin / Admin / Staff) |
| **Import/Export** | CSV import (template provided), CSV export |
| **Backups** | Manual + scheduled daily backup (ZIP of DB + uploads) |
| **Audit Trail** | Full activity log with IP, user, timestamp |
| **Shortlist** | Per-user favorites/shortlist |
| **Recycle Bin** | Soft-delete with restore |
| **Dark Mode** | Toggle dark/light theme |
| **WhatsApp Share** | One-click WhatsApp biodata sharing |
| **Security** | PBKDF2-SHA256 passwords, session management, input sanitization |

---

## Quick Start (Local)

```bash
# 1. Clone / unzip the project
cd marriage_bureau

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment file
cp .env.example .env
# Edit .env with your settings

# 5. Run
python app.py
```

Open **http://localhost:5000**

**Default Admin Login:**
- Username: `superadmin`
- Password: `Admin@123456`

> ⚠️ Change the password immediately after first login!

---

## Deploy on Render

1. Push this folder to a GitHub repository
2. Go to [render.com](https://render.com) → New → Web Service
3. Connect your GitHub repo
4. Render auto-detects `render.yaml` — click **Deploy**
5. Set environment variables in Render dashboard:
   - `SECRET_KEY` → generate a random 64-char string
   - `ADMIN_PASSWORD` → your secure password

---

## Project Structure

```
marriage_bureau/
├── app.py                  ← Main Flask application (all routes)
├── database.py             ← SQLite3 database layer
├── auth_helpers.py         ← Password hashing, session management
├── utils.py                ← File uploads, audit log, utilities
├── pdf_generator.py        ← ReportLab PDF biodata generator
├── requirements.txt
├── Procfile                ← Gunicorn start command
├── render.yaml             ← Render deployment config
├── .env.example            ← Environment variable template
│
├── static/
│   ├── css/main.css        ← Complete responsive stylesheet (dark/light)
│   └── js/main.js          ← Interactive UI, search, theme toggle
│
├── templates/
│   ├── admin/              ← All admin panel templates
│   │   ├── base.html       ← Sidebar layout with navigation
│   │   ├── dashboard.html  ← Stats, charts, recent activity
│   │   ├── profile_form.html   ← Add/Edit profile (60+ fields)
│   │   ├── profile_view.html   ← Tabbed profile detail view
│   │   ├── profiles.html       ← Searchable/filterable list
│   │   ├── matches.html        ← Match suggestion cards
│   │   ├── shortlist.html      ← Saved favorites
│   │   ├── pending.html        ← Approval queue
│   │   ├── recycle_bin.html    ← Deleted profiles
│   │   ├── backups.html        ← Backup management
│   │   ├── audit_logs.html     ← Activity trail
│   │   ├── users.html          ← Staff management
│   │   ├── settings.html       ← Bureau branding/config
│   │   └── import_csv.html     ← CSV import
│   ├── auth/               ← Login, change password
│   ├── public/             ← Public registration form
│   └── errors/             ← 403, 404, 500 pages
│
├── database/
│   └── bureau.db           ← SQLite database (auto-created)
│
├── uploads/
│   ├── photos/             ← Profile photos
│   ├── biodata/            ← Custom biodata images (PNG)
│   ├── logos/              ← Bureau logo
│   └── documents/          ← Uploaded documents
│
└── backups/                ← ZIP backup files
```

---

## User Roles

| Role | Permissions |
|------|------------|
| **Super Admin** | Everything including settings, user management, backups |
| **Admin** | Full CRUD, approve/reject, import/export, backups |
| **Staff** | View profiles, shortlist, download biodata |

---

## CSV Import Format

Download the template from **Admin → Import CSV → Download Template**

| Column | Example |
|--------|---------|
| Gender | Male / Female |
| First Name | Ram |
| Last Name | Sharma |
| Birth Date | 01/01/1995 |
| Marital Status | Never Married |
| Religion | Hindu |
| Caste | Sindhi |
| Education | B.Tech |
| Occupation | Software Engineer |
| Annual Income | 8-10 LPA |
| City | Surat |
| State | Gujarat |
| Mobile | 9999999999 |
| Email | ram@example.com |
| Father Name | Suresh Sharma |
| Mother Name | Sunita Sharma |
| Height (cm) | 175 |

---

## Biodata Image Feature

Admins can upload a **custom designed PNG/JPG biodata image** for each profile:

1. Edit any profile → scroll to **Photos & Documents**
2. Upload under **"Custom Biodata Image"**
3. View it from the profile page → **"View Biodata Image"** button
4. This opens a full-screen viewer — perfect for showing to clients on screen

---

## Security Notes

- Passwords hashed with **PBKDF2-HMAC-SHA256** (260,000 iterations)
- All user input sanitized (HTML tags stripped)
- Uploaded files stored outside web root with auth gate
- Session-based authentication with secure secret key
- SQL injection prevented via parameterized queries throughout

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask session secret | Auto-generated |
| `ADMIN_EMAIL` | Super admin email | admin@citylightsindhisamaj.org |
| `ADMIN_PASSWORD` | Super admin password | Admin@123456 |
| `BUREAU_NAME` | Bureau display name | Citylight Sindhi Samaj |
| `BUREAU_CITY` | Bureau city | Surat |
| `BUREAU_ADDRESS` | Bureau address | Citylight Area, Surat |
| `BUREAU_PHONE` | Contact phone | — |
| `BUREAU_EMAIL` | Contact email | — |

---

## Support

**Developed by Serenia Tech**
- 🌐 www.sereniatech.com
- ✉ hello@sereniatech.com

---

*Citylight Sindhi Samaj, Surat — Connecting Hearts, Building Families* 💍
