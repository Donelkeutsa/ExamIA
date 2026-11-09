# ============================================================
# ExamIA — Script de création complète du projet Django
# À exécuter depuis PowerShell, dans C:\Users\Didi\examia_backend
# (avec le venv déjà activé : (venv) doit s'afficher devant le prompt)
# ============================================================

Write-Host "Étape 1/6 : création du projet Django..." -ForegroundColor Cyan
django-admin startproject config .

Write-Host "Étape 2/6 : création de l'app core..." -ForegroundColor Cyan
python manage.py startapp core

Write-Host "Étape 3/6 : écriture de config/settings.py..." -ForegroundColor Cyan
@'
"""
Django settings for config project — ExamIA.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: à changer avant toute mise en production réelle !
SECRET_KEY = 'django-insecure-CHANGE-MOI-avant-la-mise-en-production'

DEBUG = True

ALLOWED_HOSTS = [ 192.168.204.51, 'localhost', ']


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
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


# Database — connexion PostgreSQL réelle (base + utilisateur créés le 20/08/2026)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'examia',
        'USER': 'examia_user',
        'PASSWORD': 'REMPLACE_PAR_TON_MOT_DE_PASSE',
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


# Static files
STATIC_URL = 'static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

'@ | Set-Content -Path "config\settings.py" -Encoding UTF8

Write-Host "Étape 4/6 : écriture de core/models.py..." -ForegroundColor Cyan
@'
from django.conf import settings
from django.db import models


# ------------------------------------------------------------
# 1. RÉFÉRENTIELS DE BASE
# ------------------------------------------------------------

class Classe(models.Model):
    code = models.CharField(max_length=20, unique=True)   # 'PREMIERE', 'TERMINALE'
    nom = models.CharField(max_length=50)

    def __str__(self):
        return self.nom


class Serie(models.Model):
    code = models.CharField(max_length=10, unique=True)   # 'A4', 'C', 'D', 'TI'
    nom = models.CharField(max_length=100)

    def __str__(self):
        return self.code


class Matiere(models.Model):
    code = models.CharField(max_length=30, unique=True)   # 'MATHS', 'PHYSIQUE_CHIMIE', ...
    nom = models.CharField(max_length=100)
    a_composante_ecrite = models.BooleanField(default=True)

    def __str__(self):
        return self.nom


class SerieClasseMatiere(models.Model):
    """
    Table pivot : encode quelle matière existe pour quelle série,
    à quelle classe, avec quel coefficient.
    C'est ici que vivent les règles comme "Français seulement en
    Première" ou "Philo seulement en Terminale" : on ne crée tout
    simplement pas la ligne correspondante si la matière n'existe
    pas pour cette combinaison classe/série.
    """
    serie = models.ForeignKey(Serie, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE)
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE)
    coefficient = models.DecimalField(max_digits=4, decimal_places=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["serie", "classe", "matiere"],
                name="uniq_serie_classe_matiere",
            )
        ]

    def __str__(self):
        return f"{self.serie.code} / {self.classe.code} / {self.matiere.code} (coef {self.coefficient})"


# ------------------------------------------------------------
# 2. UTILISATEURS
# ------------------------------------------------------------

class ProfilScolaire(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} — {self.serie.code} {self.classe.code}"


# ------------------------------------------------------------
# 3. ANCIENS SUJETS D'EXAMEN
# ------------------------------------------------------------

class Sujet(models.Model):
    class Session(models.TextChoices):
        PROBATOIRE = "PROBATOIRE", "Probatoire"
        BAC = "BAC", "Baccalauréat"

    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT)
    session = models.CharField(max_length=20, choices=Session.choices)
    annee = models.PositiveIntegerField()
    fichier_sujet = models.CharField(max_length=255, blank=True, null=True)
    fichier_corrige = models.CharField(max_length=255, blank=True, null=True)
    corrige_verifie = models.BooleanField(default=False)
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["classe", "serie", "matiere", "session", "annee"],
                name="uniq_sujet_classe_serie_matiere_session_annee",
            )
        ]

    def __str__(self):
        return f"{self.matiere.code} — {self.serie.code} {self.classe.code} — {self.session} {self.annee}"


# ------------------------------------------------------------
# 4. QUIZ / QUESTIONS
# ------------------------------------------------------------

class Quiz(models.Model):
    class TypeQuiz(models.TextChoices):
        SUJET = "SUJET", "Basé sur un ancien sujet"
        THEMATIQUE = "THEMATIQUE", "Thématique"

    titre = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=TypeQuiz.choices)
    sujet = models.ForeignKey(Sujet, on_delete=models.SET_NULL, null=True, blank=True)
    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titre


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    enonce = models.TextField()
    explication = models.TextField(blank=True, null=True)
    ordre = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordre"]

    def __str__(self):
        return self.enonce[:60]


class ReponseOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    texte = models.TextField()
    est_correcte = models.BooleanField(default=False)
    ordre = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordre"]

    def __str__(self):
        return self.texte[:60]


# ------------------------------------------------------------
# 5. RÉSULTATS ÉLÈVE
# ------------------------------------------------------------

class Resultat(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    score = models.DecimalField(max_digits=5, decimal_places=2)
    date_passage = models.DateTimeField(auto_now_add=True)
    termine = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user} — {self.quiz.titre} — {self.score}"


class ReponseUtilisateur(models.Model):
    resultat = models.ForeignKey(Resultat, on_delete=models.CASCADE, related_name="reponses")
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    option_choisie = models.ForeignKey(
        ReponseOption, on_delete=models.SET_NULL, null=True, blank=True
    )
    est_correcte = models.BooleanField(default=False)


# ------------------------------------------------------------
# 6. IA — SUIVI DES INTERACTIONS (coût + traçabilité)
# ------------------------------------------------------------

class InteractionIA(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    question = models.ForeignKey(Question, on_delete=models.SET_NULL, null=True, blank=True)
    prompt = models.TextField()
    reponse = models.TextField(blank=True, null=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    cout_estime = models.DecimalField(max_digits=8, decimal_places=4, blank=True, null=True)

    def __str__(self):
        return f"{self.user} — {self.date_creation:%Y-%m-%d %H:%M}"

'@ | Set-Content -Path "core\models.py" -Encoding UTF8

Write-Host "Étape 5/6 : écriture de core/admin.py..." -ForegroundColor Cyan
@'
from django.contrib import admin

from .models import (
    Classe,
    InteractionIA,
    Matiere,
    ProfilScolaire,
    Question,
    Quiz,
    ReponseOption,
    ReponseUtilisateur,
    Resultat,
    Serie,
    SerieClasseMatiere,
    Sujet,
)


@admin.register(Classe)
class ClasseAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")


@admin.register(Serie)
class SerieAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")


@admin.register(Matiere)
class MatiereAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "a_composante_ecrite")
    list_filter = ("a_composante_ecrite",)


@admin.register(SerieClasseMatiere)
class SerieClasseMatiereAdmin(admin.ModelAdmin):
    list_display = ("serie", "classe", "matiere", "coefficient")
    list_filter = ("serie", "classe")


@admin.register(ProfilScolaire)
class ProfilScolaireAdmin(admin.ModelAdmin):
    list_display = ("user", "classe", "serie", "date_creation")
    list_filter = ("classe", "serie")


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    list_display = ("matiere", "serie", "classe", "session", "annee", "corrige_verifie")
    list_filter = ("serie", "classe", "session", "annee", "corrige_verifie")
    search_fields = ("matiere__nom",)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("titre", "type", "matiere", "serie", "classe", "sujet")
    list_filter = ("type", "serie", "classe", "matiere")
    inlines = [QuestionInline]


class ReponseOptionInline(admin.TabularInline):
    model = ReponseOption
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("__str__", "quiz", "ordre")
    list_filter = ("quiz",)
    inlines = [ReponseOptionInline]


@admin.register(Resultat)
class ResultatAdmin(admin.ModelAdmin):
    list_display = ("user", "quiz", "score", "date_passage", "termine")
    list_filter = ("termine", "date_passage")


@admin.register(ReponseUtilisateur)
class ReponseUtilisateurAdmin(admin.ModelAdmin):
    list_display = ("resultat", "question", "option_choisie", "est_correcte")


@admin.register(InteractionIA)
class InteractionIAAdmin(admin.ModelAdmin):
    list_display = ("user", "question", "date_creation", "cout_estime")
    list_filter = ("date_creation",)

'@ | Set-Content -Path "core\admin.py" -Encoding UTF8

Write-Host "Étape 6/6 : vérification..." -ForegroundColor Cyan
dir
Write-Host ""
Write-Host "TERMINÉ. N'oublie pas d'ouvrir config\settings.py et de remplacer" -ForegroundColor Yellow
Write-Host "REMPLACE_PAR_TON_MOT_DE_PASSE par le vrai mot de passe de examia_user." -ForegroundColor Yellow
Write-Host "Ensuite : python manage.py makemigrations core" -ForegroundColor Yellow
Write-Host "          python manage.py migrate" -ForegroundColor Yellow
Write-Host "          python manage.py createsuperuser" -ForegroundColor Yellow
Write-Host "          python manage.py runserver" -ForegroundColor Yellow
