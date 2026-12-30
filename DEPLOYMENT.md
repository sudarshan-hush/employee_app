# Production deployment

Django's development server (`manage.py runserver`) prints:

> This is a development server. Do not use it in a production setting. Use a
> production WSGI or ASGI server instead. For more information on production
> servers see: https://docs.djangoproject.com/en/6.1/howto/deployment/

This project is ready for a WSGI server with production defaults when
`DJANGO_DEBUG=False`. Nothing else is required beyond the steps below.

## 1. Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

(Linux/macOS: `.venv/bin/python -m pip install -r requirements.txt`.)

This includes `waitress` (cross-platform production WSGI server) and
`whitenoise` (serves compressed static files without nginx).

## 2. Configure environment variables

Copy `.env.example` to `.env` (never commit `.env`), or set variables in your
process manager / hosting panel. For production at minimum:

```env
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<long random secret, 50+ chars, keep it private>
DJANGO_ALLOWED_HOSTS=app.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://app.example.com
DB_NAME=employee_app
DB_USER=postgres
DB_PASSWORD=<db password>
DB_HOST=localhost
DB_PORT=5432
BREVO_API_KEY=<brevo api key>
BREVO_FROM_EMAIL=<verified sender address>
```

If a trusted reverse proxy terminates HTTPS and sets `X-Forwarded-Proto`, also
set:

```env
DJANGO_TRUST_X_FORWARDED_PROTO=True
```

When `DJANGO_DEBUG=False`, these security settings default to safe production
values (override only if you know why):

| Setting | Production default |
| --- | --- |
| `SECURE_SSL_REDIRECT` | `True` (HTTP → HTTPS) |
| `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` | `True` |
| `SECURE_HSTS_SECONDS` | `31536000` (1 year) |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` / `SECURE_HSTS_PRELOAD` | `True` |
| `ALLOWED_HOSTS` | required from `DJANGO_ALLOWED_HOSTS` |
| `SECRET_KEY` | required from `DJANGO_SECRET_KEY` (no insecure fallback) |

`/health` is exempt from the HTTPS redirect (`SECURE_REDIRECT_EXEMPT`) so load
balancer probes get `200 {"status": "ok"}` over plain HTTP.

## 3. Collect static files

```powershell
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

This writes compressed assets into `staticfiles/` (gitignored). WhiteNoise
serves them through the app — no separate static-server configuration needed.

## 4. Run a production server (not `runserver`)

Cross-platform (Windows/Linux/macOS), via Waitress:

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 config.wsgi:application
```

Linux alternative with Gunicorn (install it with `pip install gunicorn`):

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

Put nginx/Caddy/your platform's load balancer in front for TLS, or use the
hosting provider's HTTPS terminator with the proxy variables above.

## 5. Verify before going live

```powershell
# with production env vars loaded (DJANGO_DEBUG=False)
.\.venv\Scripts\python.exe manage.py check --deploy
.\.venv\Scripts\python.exe manage.py migrate
```

Expected: `System check identified no issues (0 silenced).`

## Notes

- `GET /v1/models` returning `404` in logs is an internet bot probing for an
  OpenAI-compatible API; this app does not expose one. It is harmless — no
  route is needed.
- Never run with `DJANGO_DEBUG=True` on a public server.
