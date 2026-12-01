# SafeRaasta

A women's safety app. A Flask web app (SQLite or MySQL) to keep trusted contacts close, record your location in an emergency and read safety tips.

> **This app does not contact anyone by itself.** The SOS button saves your location. You then call, text or WhatsApp someone from your own phone. In a real emergency, call your local emergency number (112 in India).

## Features

| Area | What it does |
|------|--------------|
| SOS | Saves your location and time, and puts a map link into Text and WhatsApp messages. Call 112 and 181 buttons. |
| Contacts | Up to 20 trusted contacts, with one-tap Call, Text and WhatsApp. |
| History | Your past alerts, each with a map link. Delete any of them. |
| Live location | Shows your coordinates. Nothing is stored. |
| Safety tips | Users read them. Admins publish and delete them. |
| Accounts | Sign up with an age check, log in, change or reset password, delete account. |
| Admin | Totals, paginated users and SOS alerts, tip management. |

## Demo login

Run the app and open `/login`. Tap **Enter as user** or **Enter as admin**, or type:

| Role | ID | Password |
|------|----|----------|
| User | `user@demo.test` | `Demo@1234` |
| Admin | `admin@demo.test` | `Demo@1234` |

The accounts are created automatically.

> **This password is public.** The demo admin can see every user's details and SOS locations. By default demo mode is on only for a local SQLite setup opened through `localhost`. It is off with MySQL, behind production settings, or from other computers. `DEMO_MODE=1` forces it on: use that only for a demonstration site with no real users. `DEMO_MODE=0` turns it off and locks the demo accounts.

## Use it like a phone app

Open the site in the phone browser, then choose **Add to Home screen** (Android) or **Share > Add to Home Screen** (iPhone). It opens full screen with a bottom tab bar and a central SOS button, and shows a call screen when offline.

Installing, offline support and location all need **HTTPS** on a phone. Plain `http://` works only on `localhost`.

## Setup

New to the project? Follow the step-by-step [setup guide (PDF)](docs/SETUP_GUIDE.pdf).

You need Python 3.12 or newer. The database is **SQLite** by default, a local file that needs no server. MySQL 8 also works. Commands are for Windows PowerShell.

### 1. Install

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On Linux or macOS use `python3 -m venv .venv` and `source .venv/bin/activate`.

### 2. Configure

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env` and paste the printed value into `SECRET_KEY`.

### 3. Choose a database

**SQLite (default).** Nothing else to do. The file `instance/women_safety.db` is created on first run. It holds personal data: it is ignored by git, so keep it private and back it up.

**MySQL.** In `.env` set `DB_ENGINE=mysql`, `DB_USER` and `DB_PASSWORD`, then create or upgrade the tables:

```powershell
flask --app app init-db
```

On a database made with the older SQL this adds what is missing and keeps your data. Back it up first. The user that runs `init-db` needs permission to create and alter tables. The app itself only needs `SELECT`, `INSERT`, `UPDATE` and `DELETE`.

Data is not copied between the two when you switch.

SQLite suits one server with light traffic. Use MySQL for several servers or many simultaneous writes.

### 4. Run

```powershell
python app.py      # development
python serve.py    # Waitress server
```

Open <http://127.0.0.1:5000>. Browsers allow location access only on `localhost`/`127.0.0.1` or over HTTPS.

### 5. Make an admin

Register in the app, then:

```powershell
flask --app app make-admin you@example.com
```

An **Admin** link appears in the top bar.

## Configuration

All settings are environment variables, listed with comments in [.env.example](.env.example).

**Password reset.** Set `SMTP_HOST` and `MAIL_FROM` (STARTTLS) to email reset links. Without them, create a link yourself and send it to the user:

```powershell
flask --app app reset-link user@example.com
```

Links work once and expire after 30 minutes.

## Tests

Every test runs on SQLite and on MySQL. Without a MySQL server the MySQL half is skipped. MySQL tests create and drop databases named `women_safety_test` and `women_safety_legacy_test`.

```powershell
pip install -r requirements-dev.txt
$env:TEST_DB_USER = "root"; $env:TEST_DB_PASSWORD = "your-password"   # MySQL only
pytest
pip-audit -r requirements.txt
```

GitHub Actions runs both on pushes to `main` and on pull requests.

## Backups

SQLite:

```powershell
flask --app app backup-db
```

MySQL:

```powershell
.\scripts\backup.ps1 -MysqlDump "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe"
```

Dumps go to `backups/` (ignored by git) and are removed after 14 days. Schedule the script, copy dumps to another machine, and practise a restore.

## Going to production

- [ ] Set `DEMO_MODE=0`.
- [ ] Change any database password that was ever committed to git.
- [ ] Put an HTTPS reverse proxy in front of `serve.py`.
- [ ] Set `APP_BASE_URL`, `SESSION_COOKIE_SECURE=1`, `FORCE_HTTPS=1` and `TRUST_PROXY=1`. Leave `FLASK_DEBUG=0`.
- [ ] With MySQL, use a limited database user. With SQLite, restrict who can read the database file.
- [ ] With more than one process, set `RATELIMIT_STORAGE_URI` to a shared store (install its client library).
- [ ] Monitor `/healthz` and collect the server logs.
- [ ] Set `PRIVACY_CONTACT_EMAIL` and have the privacy notice and age limit reviewed for your country.
- [ ] Check that the helpline numbers (112, 181) are right where your users are.

## Routes

| Route | Methods | Access |
|-------|---------|--------|
| `/`, `/privacy`, `/credits`, `/healthz`, `/sw.js` | GET | Public |
| `/register`, `/login`, `/forgot-password`, `/reset-password/<token>` | GET, POST | Public |
| `/logout` | POST | Anyone |
| `/demo-login` | POST | Demo mode only |
| `/dashboard`, `/safety`, `/alert-history`, `/live-location` | GET | Logged in |
| `/contacts`, `/profile`, `/change-password` | GET, POST | Logged in |
| `/send-sos` | POST (JSON) | Logged in |
| `/delete-contact/<id>`, `/delete-alert/<id>`, `/account/delete` | POST | Owner |
| `/admin/dashboard` | GET | Admin |
| `/admin/tips` | GET, POST | Admin |
| `/delete-tip/<id>` | POST | Admin |

Every POST needs a CSRF token (form field `csrf_token`, or header `X-CSRFToken`).

`/send-sos` takes `{"latitude": 23.2599, "longitude": 77.4126, "accuracy": 20}` and returns `success` and `message` with status 200, 400, 401, 429 or 503.

## Project structure

```
app.py, serve.py       Entry points
safety_app/
  __init__.py          App factory and error pages
  config.py            Environment settings
  security.py          CSRF, rate limits, sessions, headers
  validators.py        Input checks
  db.py                SQLite and MySQL access
  migrations.py        Versioned schema changes
  auth.py, main.py, admin.py   Routes
  accounts.py, mail.py Password reset and account deletion
  cli.py               init-db, make-admin, reset-link
templates/, static/    Pages, styles, scripts, fonts, photos and app icons
static/sw.js           Offline screen (never caches pages)
tests/                 pytest suite
scripts/backup.ps1     Database backup
database*.sql          Old query history, no longer used
```

## Credits

Photos are from Wikimedia Commons under Creative Commons licences, recorded in [safety_app/photo_credits.json](safety_app/photo_credits.json) and shown at `/credits`. Keep that page if you keep the photos. Fonts are under the SIL Open Font License (`static/fonts/`).

## Limitations

- No automatic SMS or email to contacts. That needs a paid messaging provider.
- Phone numbers must be 10 digits, with one country code for everyone (`PHONE_COUNTRY_CODE`).
- Logging out clears the cookie in that browser. A copied cookie stays valid until it expires (12 hours idle) or the password changes.
- Sign-up says when an email is already registered.
- The age check relies on the date the person enters, and applies to new accounts only.
- No two-factor authentication, audit log or error tracking service.
