# Agent guide

Instructions for AI coding agents working in this repository. See `README.md` for setup, routes and limitations.

## What this is

The product is called **SafeRaasta**. The package, database and repository keep the older `safety` names.

A server-rendered Flask app with SQLite (default) or MySQL. No ORM, no frontend framework, no build step.

## Layout

- `safety_app/`: application package. Routes are in `auth.py`, `main.py` and `admin.py` (blueprints).
- `safety_app/db.py`: use `query_one`, `query_all`, `execute`, or `transaction()` for several statements.
- SQL must run on both engines: `%s` placeholders, no engine-specific syntax such as `INTERVAL` or `UPDATE ... JOIN`. Pass times as UTC strings in `db.TIME_FORMAT`. Catch `db.DatabaseError` / `db.IntegrityError`.
- `safety_app/migrations.py`: schema. Add each new numbered step to both `MIGRATIONS` (MySQL) and `SQLITE_MIGRATIONS`; never edit a released one. Steps must be safe to run on an older hand-made database.
- `templates/`: all pages extend `base.html` (except `error.html`).
- `static/`: one stylesheet and small plain JavaScript files.
- `tests/`: pytest, run once on SQLite and once on MySQL.

## Commands

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
flask --app app init-db
python app.py                  # http://127.0.0.1:5000
pytest                         # set TEST_DB_USER / TEST_DB_PASSWORD
pip-audit -r requirements.txt
```

## Conventions

- Protect pages with `@login_required` or `@admin_required`.
- Use parameterized queries (`%s`). Never build SQL from user input.
- Filter user-owned records by `g.user["id"]`, including updates and deletes.
- Validate on the server in `validators.py`. HTML attributes are not enough.
- State changes use POST with a CSRF token, then redirect with `flash(message, "success" | "error")`.
- The Content Security Policy blocks inline scripts, `style=` attributes, `on...=` handlers and third-party assets. Put code in `static/`.
- Leave Jinja auto-escaping on. In JavaScript use `textContent`, not `innerHTML`.
- Store times in UTC and render them with the `when()` macro.
- Do not log passwords, tokens, emails, phone numbers or locations.
- Pin new dependencies to exact versions.
- Write user-facing text in plain English.

## UI

- Colours are variables at the top of `style.css`. Red is reserved for emergency and destructive actions.
- Check pages at 360px wide. Logged-in phones use the bottom tab bar.
- Keep touch targets at least 44px, and keep visible focus styles.
- Fonts: Plus Jakarta Sans for headings, Inter for text. Both are self-hosted. Do not load assets from other sites.
- Look: thick ink outlines, hard offset shadows, truck-art colours. Page width is capped by `--max` (1450px).
- Motion must respect `prefers-reduced-motion`, and never delay SOS or call buttons.
- `static/js/city.js` is the home page 3D scene (plain WebGL).
- Do not cache pages in `sw.js`; they contain personal data. Change `CACHE` when the cached file list changes.
- New photos need an openly licensed source, an entry in `photo_credits.json`, WebP at 640 and 1400 wide, and no identifiable faces.

## Rules

- Never claim in UI text or docs that SOS notifies anyone. It only saves a location.
- Calling 112 and messaging contacts must keep working when saving fails.
- Never commit `.env` or any secret.
- Demo accounts (`safety_app/demo.py`) have a public password. Never widen when demo mode is on by default.
- Do not add `Co-Authored-By` or any AI attribution to commit messages or pull requests.
- Do not run `database2.sql`; it is old query history.
- Update `.env.example` and `README.md` when settings, routes or the schema change.
- Ask before deleting or altering data in an existing database.
- Add or update tests with every behaviour change.
