"""
Django settings for config project — ExamIA.

Ce fichier fonctionne à l'identique en local (aucune variable
d'environnement de prod définie -> config actuelle inchangée) et en
production sur Render (variables d'environnement définies dans le
tableau de bord Render -> bascule automatique PostgreSQL distant +
stockage R2 + fichiers statiques compressés).
"""

import os
from pathlib import Path

import dj_database_url

   from dotenv import load_dotenv
   load_dotenv(BASE_DIR / ".env")

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: en production, DEFINIS la variable d'environnement
# SECRET_KEY sur Render avec une vraie valeur aléatoire (jamais celle
# ci-dessous, qui n'est qu'un repli pour le développement local).
SECRET_KEY = os.environ.get(
    'SECRET_KEY', 'django-insecure-CHANGE-MOI-avant-la-mise-en-production'
)

# DEBUG=False en production — définis DEBUG=False dans les variables
# d'environnement Render. En local, reste à True par défaut.
DEBUG = os.environ.get('DEBUG', 'True') == 'True'

# En production, définis ALLOWED_HOSTS avec ton vrai domaine Render
# (ex: "examia-backend.onrender.com"), plusieurs domaines séparés par
# des virgules si besoin. En local, '*' reste accepté.
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "192.168.19.51"] if DEBUG else os.environ.get('ALLOWED_HOSTS', '').split(',')

# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'django_filters',
    'core',
]

REST_FRAMEWORK = {
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',  # pratique pour l'API navigable
    ],
    # Anti brute-force sur les endpoints d'authentification — limite
    # par adresse IP (pas par compte, pour ne pas bloquer un élève à
    # cause de tentatives d'un autre sur la même box/wifi partagé).
    'DEFAULT_THROTTLE_RATES': {
        'connexion': '5/min',
        'inscription': '10/hour',
    },
    # Pas de IsAuthenticated par défaut ici : les listes publiques
    # (classes/séries/matières/sujets/quiz) restent consultables sans
    # compte. Seules les vues personnelles (corrections, chat,
    # résultats, quota) déclarent IsAuthenticated individuellement.
}

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # sert les fichiers statiques en prod
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# En local : ta config PostgreSQL habituelle (inchangée).
# En production : Render fournit automatiquement une variable
# d'environnement DATABASE_URL pointant vers la base PostgreSQL
# Render que tu crées — dj_database_url la traduit pour Django.
if os.environ.get('DATABASE_URL'):
    DATABASES = {
        'default': dj_database_url.parse(
            os.environ['DATABASE_URL'], conn_max_age=600
        )
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': 'examia',
            'USER': 'examia_user',
            'PASSWORD': '***SUPPRIME***',
            'HOST': 'localhost',
            'PORT': '5432',
        }
    }


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Internationalization
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Douala'
USE_I18N = True
USE_TZ = True


# Fichiers statiques (CSS/JS de l'admin Django) — WhiteNoise les sert
# directement depuis l'appli en production, pas besoin de service à part.
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# IMPORTANT : 'default' (fichiers médias — PDF, photos) DOIT être
# défini ici, même en local sans R2, sinon Django plante dès qu'un
# fichier média est lu (ex : génération de quiz qui lit un PDF).
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

# Fichiers médias (PDF de sujets, photos de corrections).
# En local : stockage sur le disque (comme aujourd'hui, via le
# 'default' défini juste au-dessus).
# En production : si les identifiants R2 sont présents dans les
# variables d'environnement, bascule automatiquement sur Cloudflare
# R2 (stockage persistant, survit aux redéploiements) — indispensable
# puisque le disque de Render lui-même est effacé à chaque redéploiement.
if os.environ.get('AWS_STORAGE_BUCKET_NAME'):
    STORAGES = {
        **STORAGES,
        'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
        },
    }
    AWS_ACCESS_KEY_ID = os.environ['AWS_ACCESS_KEY_ID']
    AWS_SECRET_ACCESS_KEY = os.environ['AWS_SECRET_ACCESS_KEY']
    AWS_STORAGE_BUCKET_NAME = os.environ['AWS_STORAGE_BUCKET_NAME']
    AWS_S3_ENDPOINT_URL = os.environ['AWS_S3_ENDPOINT_URL']  # URL R2 de ton compte Cloudflare
    AWS_S3_REGION_NAME = 'auto'
    AWS_S3_ADDRESSING_STYLE = 'virtual'
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False
    # URL publique de tes fichiers (domaine R2.dev ou domaine personnalisé
    # que tu configures dans Cloudflare) :
    AWS_S3_CUSTOM_DOMAIN = os.environ.get('AWS_S3_CUSTOM_DOMAIN')
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/' if AWS_S3_CUSTOM_DOMAIN else 'media/'
else:
    MEDIA_URL = 'media/'
    MEDIA_ROOT = BASE_DIR / 'media'

# Clé API Google Gemini pour la fonctionnalité IA.
GEMINI_API_KEY = os.environ.get(
    'GEMINI_API_KEY', '***SUPPRIME***'
)

# Nombre maximum d'appels IA "coûteux" (correction + question libre)
# autorisés par appareil et par jour. Les explications de question
# servies depuis le cache NE comptent PAS dans ce quota (elles ne
# coûtent rien). Ajuste cette valeur selon ton budget réel.
QUOTA_IA_QUOTIDIEN = 10

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Envoi d'email (validation d'inscription) via Gmail SMTP — nécessite
# un mot de passe d'application Gmail (PAS ton vrai mot de passe),
# généré sur myaccount.google.com/apppasswords.
# ⚠️ À RECOLLER : je n'ai jamais reçu ces deux valeurs, remplace-les.
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', 'kkeutsafils@gmail.com')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '***SUPPRIME***')
DEFAULT_FROM_EMAIL = f'ExamIA <{EMAIL_HOST_USER}>'