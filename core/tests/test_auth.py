"""Cas d'usage des comptes : inscription, confirmation par e-mail, connexion, déconnexion."""

import re

from django.contrib.auth.models import User
from django.core import mail
from django.core.signing import TimestampSigner
from rest_framework.authtoken.models import Token


def _lien_de_confirmation():
    return re.search(r"/api/auth/verifier-email/[^/\s]+/", mail.outbox[-1].body).group(0)


def test_parcours_complet_inscription_confirmation_connexion(api, db):
    r = api.post("/api/auth/inscription/", {"email": " Nouvel@Eleve.cm ", "password": "secret1"}, format="json")
    assert r.status_code == 201 and r.json()["email"] == "nouvel@eleve.cm"
    assert len(mail.outbox) == 1

    # avant confirmation : connexion refusée avec un message utile
    r = api.post("/api/auth/connexion/", {"email": "nouvel@eleve.cm", "password": "secret1"}, format="json")
    assert r.status_code == 403

    assert api.get(_lien_de_confirmation()).status_code == 200
    assert User.objects.get(username="nouvel@eleve.cm").is_active

    r = api.post("/api/auth/connexion/", {"email": "nouvel@eleve.cm", "password": "secret1"}, format="json")
    assert r.status_code == 200
    jeton = r.json()["token"]

    api.credentials(HTTP_AUTHORIZATION=f"Token {jeton}")
    assert api.get("/api/auth/profil/").json() == {"email": "nouvel@eleve.cm"}
    assert api.post("/api/auth/deconnexion/").status_code == 200
    assert not Token.objects.filter(key=jeton).exists()


def test_inscription_refusee(api, eleve):
    cas = [
        {"email": "", "password": "secret1"},
        {"email": "pas-un-email", "password": "secret1"},
        {"email": "a@b.cm", "password": "123"},
        {"email": "eleve@test.cm", "password": "secret1"},  # déjà inscrit
    ]
    for donnees in cas:
        assert api.post("/api/auth/inscription/", donnees, format="json").status_code == 400


def test_echec_envoi_mail_supprime_le_compte(api, db, settings):
    settings.EMAIL_BACKEND = "backend.inexistant"
    r = api.post("/api/auth/inscription/", {"email": "x@y.cm", "password": "secret1"}, format="json")
    assert r.status_code == 503
    assert not User.objects.filter(username="x@y.cm").exists()


def test_liens_invalides(api, db):
    assert api.get("/api/auth/verifier-email/nimporte-quoi/").status_code == 400
    lien_compte_inconnu = TimestampSigner(salt="verification-email-examia").sign("99999")
    assert api.get(f"/api/auth/verifier-email/{lien_compte_inconnu}/").status_code == 404


def test_lien_expire(api, eleve, monkeypatch):
    lien = TimestampSigner(salt="verification-email-examia").sign(str(eleve.id))
    import time

    vrai_time = time.time
    monkeypatch.setattr(time, "time", lambda: vrai_time() + 49 * 3600)
    assert api.get(f"/api/auth/verifier-email/{lien}/").status_code == 400


def test_mauvais_mot_de_passe(api, eleve):
    r = api.post("/api/auth/connexion/", {"email": "eleve@test.cm", "password": "faux"}, format="json")
    assert r.status_code == 401
    assert api.post("/api/auth/connexion/", {"email": "eleve@test.cm"}, format="json").status_code == 400
