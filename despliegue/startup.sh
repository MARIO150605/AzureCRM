#!/bin/sh
# ===== PARTE 1.3 · Arranque de Flask en Azure App Service =====
exec gunicorn --bind 0.0.0.0:${PORT:-8000} --timeout 120 web.app:app
