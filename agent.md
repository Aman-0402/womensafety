# Agent guide

Instructions for AI coding agents working in this repository. See `README.md` for setup, routes and limitations.

## What this is

A server-rendered Flask app with MySQL. No ORM, no frontend framework, no build step.

## Layout

- `safety_app/`: application package. Routes are in `auth.py`, `main.py` and `admin.py` (blueprints).
- `safety_app/db.py`: use `query_one`, `query_all`, `execute`, or `transaction()` for several statements.
- `safety_app/migrations.py`: schema. Add a new numbered step; never edit a released one. Steps must be safe to run on an older hand-made database.
- `templates/`: all pages extend `base.html` (except `error.html`).
- `static/`: one stylesheet and small plain JavaScript files.
- `tests/`: pytest against a real MySQL server.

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
- Use system fonts. Do not load fonts or scripts from other sites.

## Rules

- Never claim in UI text or docs that SOS notifies anyone. It only saves a location.
- Calling 112 and messaging contacts must keep working when saving fails.
- Never commit `.env` or any secret.
- Do not add `Co-Authored-By` or any AI attribution to commit messages or pull requests.
- Do not run `database2.sql`; it is old query history.
- Update `.env.example` and `README.md` when settings, routes or the schema change.
- Ask before deleting or altering data in an existing database.
- Add or update tests with every behaviour change.
