"""
Production settings — Render (hosting) + Supabase (Postgres) + Upstash (Redis).
File goes to: config/settings/production.py

This file assumes base.py already defines: env, BASE_DIR, INSTALLED_APPS,
MIDDLEWARE, SIMPLE_JWT, ASGI_APPLICATION, STATICFILES_STORAGE, etc.
Only what differs for production lives here.
"""
import dj_database_url
from .base import *  # noqa

# ── Core ─────────────────────────────────────────────────────────────────────
DEBUG = False

# Render gives your service a domain like quizlive-backend.onrender.com
# Add it (and any custom domain) via the ALLOWED_HOSTS env var, comma-separated.
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[".onrender.com"])

# ── Database — Supabase Postgres ────────────────────────────────────────────
DATABASES = {
    "default": dj_database_url.config(
        default=env("DATABASE_URL"),
        conn_max_age=600,
        ssl_require=True,   # Supabase requires SSL
    )
}

# ── Redis — Upstash (rediss:// = TLS already in the URL) ───────────────────
REDIS_URL = env("REDIS_URL")  # e.g. rediss://default:xxxx@xxxx.upstash.io:6379

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [REDIS_URL],
        },
    },
}

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
    }
}

# ── CORS — only your deployed frontend domain(s) ────────────────────────────
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# CSRF needs the same trusted origins (with scheme) for POST requests to work
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# ── Security — HTTPS enforced (Render terminates SSL, forwards this header) ─
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT     = True
SESSION_COOKIE_SECURE   = True
CSRF_COOKIE_SECURE      = True
SECURE_HSTS_SECONDS     = 60 * 60 * 24 * 7   # 1 week — safe starting value
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# ── Static files — WhiteNoise serves them directly from Django ─────────────
# STATIC_ROOT / STATICFILES_STORAGE already set in base.py — no change needed.
# Render build step must run: python manage.py collectstatic --noinput
