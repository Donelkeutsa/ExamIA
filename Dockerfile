# Image Docker du backend ExamIA (Django + DRF), en deux étapes :
#   1. "builder" : installe les dépendances Python dans un environnement virtuel
#   2. "runtime" : image finale légère qui ne contient que le venv et le code
# Lancement : docker build -t examia . && docker run -p 8000:8000 --env-file .env examia

# ---------- Étape 1 : construction des dépendances ----------
FROM python:3.13-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# On copie requirements.txt seul d'abord : tant qu'il ne change pas,
# Docker réutilise cette couche en cache et ne réinstalle rien.
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---------- Étape 2 : image d'exécution ----------
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings \
    PORT=8000

# Utilisateur sans droits administrateur : l'appli ne tourne pas en root.
RUN useradd --create-home --uid 1000 examia

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=examia:examia . .

# Fichiers statiques (admin Django) préparés au build et servis par WhiteNoise.
# La clé n'est utilisée que pour cette commande, jamais à l'exécution.
RUN SECRET_KEY=build-only DEBUG=False ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput \
    && sed -i "s/\r$//" docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
    && mkdir -p media && chown -R examia:examia staticfiles media

USER examia
EXPOSE 8000

# Vérifie que le serveur répond (Docker marque le conteneur "healthy").
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/admin/login/', timeout=4)"

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY:-2} --timeout 120 --access-logfile -"]
