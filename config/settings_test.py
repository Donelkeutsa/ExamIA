"""
Réglages utilisés UNIQUEMENT par pytest.

- Base SQLite en mémoire : pas besoin de PostgreSQL ni de droits CREATEDB.
- Aucun appel réseau : les e-mails restent en mémoire et l'IA est remplacée
  par un faux fournisseur dans les tests (voir conftest.py).
"""

import tempfile

from .settings import *  # noqa: F401,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests plus rapides
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
GEMINI_API_KEY = ""

MEDIA_ROOT = tempfile.mkdtemp(prefix="examia-tests-")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"connexion": "1000/min", "inscription": "1000/min"},
}
