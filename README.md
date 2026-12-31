# ExamIA — Backend

[![CI](https://github.com/Donelkeutsa/ExamIA/actions/workflows/ci.yml/badge.svg)](https://github.com/Donelkeutsa/ExamIA/actions/workflows/ci.yml)

**ExamIA** est une application mobile qui aide les élèves du secondaire à préparer leurs examens : anciens sujets, quiz, correction de copies et un assistant IA qui explique les questions.
Ce dépôt contient l'**API REST** (Django) utilisée par l'application mobile Flutter → [examia_app](https://github.com/Donelkeutsa/examia_app).

<p align="center">
  <img src="docs/captures/accueil.png" alt="Accueil : choix de la classe" width="250">
  <img src="docs/captures/sujets.png" alt="Anciens sujets" width="250">
  <img src="docs/captures/correction.png" alt="Correction d'un sujet par l'IA" width="250">
</p>

## Fonctionnalités

- **Sujets d'examen** : consultation des anciens sujets (PDF) par classe, série et matière
- **Quiz** : quiz par matière, tirage aléatoire de questions (« pool »), enregistrement des résultats
- **Explications par l'IA** : l'élève demande pourquoi une réponse est juste ou fausse
- **Correction de copie par l'IA** : l'élève envoie sa réponse (texte ou photo) et reçoit une correction commentée
- **Chat IA** : un assistant qui répond aux questions de l'élève, avec historique des conversations
- **Génération automatique de quiz** à partir d'un sujet PDF (commande d'administration)
- **Comptes élèves** : inscription avec validation par email, connexion par token
- **Maîtrise des coûts** : quota d'appels IA par appareil et par jour, explications mises en cache

## Technologies

| Domaine | Outils |
|---|---|
| API | Python, Django, Django REST Framework |
| Base de données | PostgreSQL |
| Intelligence artificielle | Google Gemini |
| Authentification | Token DRF, validation par email (Gmail SMTP), limitation des tentatives de connexion |
| Déploiement | Render, WhiteNoise (fichiers statiques), Cloudflare R2 (fichiers des sujets) |
| Application mobile | Flutter ([examia_app](https://github.com/Donelkeutsa/examia_app)) |

## Principaux endpoints

Toutes les routes commencent par `/api/`.

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/auth/connexion/` | Connexion (limitée à 5 tentatives par minute) |
| GET | `/classes/`, `/series/`, `/programme/` | Données de référence |
| GET | `/sujets/`, `/sujets/<id>/` | Liste et détail des sujets |
| GET | `/quiz/`, `/quiz/<id>/`, `/quiz/pool/` | Quiz et tirage de questions |
| POST | `/resultats/` | Enregistrer le score d'un quiz |
| POST | `/questions/<id>/expliquer/` | Explication d'une question par l'IA |
| GET/POST | `/corrections/` | Historique et envoi d'une copie à corriger |
| GET/POST | `/chat/`, `/chat/conversations/` | Chat avec l'assistant IA |
| GET | `/quota/` | Appels IA restants aujourd'hui |

## Structure du projet

```
├── config/
│   ├── settings.py        # Configuration (lit les secrets depuis .env)
│   └── urls.py
├── core/
│   ├── models.py          # Classes, séries, sujets, quiz, résultats, conversations…
│   ├── services_ia.py     # Appels à Gemini : explications, corrections, chat, génération de quiz
│   ├── views_*.py         # Vues de l'API (auth, quiz, corrections, chat, résultats)
│   └── management/commands/
│       ├── generer_quiz_ia.py        # Génère des quiz à partir des sujets PDF
│       ├── import_sujets_dossier.py  # Importe un dossier de sujets PDF
│       └── seed_v1.py                # Données de départ
├── .env.example           # Modèle des variables d'environnement
└── requirements.txt
```

## Lancer le projet en local

**Prérequis** : Python 3.12+, PostgreSQL, une clé API Google Gemini.

```bash
git clone https://github.com/Donelkeutsa/ExamIA.git
cd ExamIA
python -m venv venv
venv\Scripts\activate            # Windows (Linux/Mac : source venv/bin/activate)
pip install -r requirements.txt
```

Copier `.env.example` en `.env` et remplir les valeurs :

```
SECRET_KEY=...
DEBUG=True
DATABASE_URL=postgres://utilisateur:motdepasse@localhost:5432/examia
GEMINI_API_KEY=...
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
```

Puis :

```bash
python manage.py migrate
python manage.py seed_v1                 # données de départ
python manage.py createsuperuser         # accès à /admin
python manage.py runserver 0.0.0.0:55000
```

L'API est disponible sur `http://127.0.0.1:55000/api/`.


## Lancer avec Docker

L'image est construite en **deux étapes** (installation des dépendances, puis image d'exécution légère sans outils de build) et tourne avec un utilisateur non administrateur. Au démarrage, le conteneur applique les migrations puis lance **gunicorn**.

```bash
docker build -t examia .
docker run -p 8000:8000 --env-file .env -e DATABASE_URL=postgres://examia_user:MOT_DE_PASSE@host.docker.internal:5432/examia examia
```

L'API répond alors sur http://localhost:8000 (par exemple http://localhost:8000/admin/).

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Base PostgreSQL (`postgres://utilisateur:mot_de_passe@hôte:5432/base`) |
| `SECRET_KEY` | Clé secrète Django (obligatoire en production) |
| `DEBUG` | `False` en production |
| `ALLOWED_HOSTS` | Domaines autorisés, séparés par des virgules |
| `GEMINI_API_KEY` | Clé de l'API Gemini |
| `PORT` | Port d'écoute (8000 par défaut) |

## Sécurité

- Aucun secret dans le code : toutes les clés sont lues depuis un fichier `.env` non versionné
- Historique Git nettoyé avec `git filter-repo` (anciennes clés supprimées et révoquées)
- Hook **gitleaks** (via pre-commit) qui bloque automatiquement tout commit contenant un secret

<img src="docs/captures/hook_gitleaks.png" alt="gitleaks bloque un commit contenant une clé" width="600">
## Qualité du code

À chaque push, GitHub Actions lance automatiquement :

- **Ruff** (linter) : `ruff check .`
- **pytest** : 40 tests, avec un **seuil de couverture de 70 %** (actuellement ≈ 82 %)

En local :

```bash
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

## Vidéo démo

## Auteur

**FOLEFACK KEUTSA DONEL** — Ingénieur  en génie logiciel · [GitHub](https://github.com/Donelkeutsa)
