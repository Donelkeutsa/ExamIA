"""Cas d'usage : correction d'une copie (texte, photo, PDF du sujet, quota)."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from conftest import FauxFournisseurIA
from core.domain.exceptions import ErreurServiceIA
from core.interface.views.correction import CorrigerReponseView
from core.models import MessageChat, SoumissionCorrection


def test_correction_avec_photo_et_pdf(api_eleve, sujet_pdf, faux_ia, monkeypatch):
    monkeypatch.setattr(CorrigerReponseView, "fournisseur_ia", faux_ia)
    photo = SimpleUploadedFile("copie.jpg", b"fausse-image", content_type="image/jpeg")

    r = api_eleve.post("/api/corrections/", {"sujet": sujet_pdf.id, "image": photo}, format="multipart")

    assert r.status_code == 200
    body = r.json()
    assert body["correction"] == "Réponse de test"
    assert body["quota"] == {"utilises": 1, "limite": 10, "restant": 9}
    types = [p.type_mime for p in faux_ia.appels[0]["pieces"]]
    assert types == ["application/pdf", "image/jpeg"]
    assert SoumissionCorrection.objects.get().statut == SoumissionCorrection.Statut.TERMINEE
    assert MessageChat.objects.count() == 2  # la correction rejoint le fil de discussion

    historique = api_eleve.get("/api/corrections/").json()
    assert historique[0]["sujet_label"].startswith("Mathématiques")


def test_correction_vide_400(api_eleve):
    r = api_eleve.post("/api/corrections/", {}, format="multipart")
    assert r.status_code == 400


def test_correction_exige_un_compte(api, db):
    assert api.post("/api/corrections/", {"texte_reponse": "x"}).status_code == 401


@override_settings(QUOTA_IA_QUOTIDIEN=1)
def test_quota_depasse_429(api_eleve, faux_ia, monkeypatch):
    monkeypatch.setattr(CorrigerReponseView, "fournisseur_ia", faux_ia)
    assert api_eleve.post("/api/corrections/", {"texte_reponse": "a"}).status_code == 200
    r = api_eleve.post("/api/corrections/", {"texte_reponse": "b"})
    assert r.status_code == 429
    assert len(faux_ia.appels) == 1


def test_echec_ia_marque_la_soumission_en_erreur(api_eleve, monkeypatch):
    monkeypatch.setattr(
        CorrigerReponseView, "fournisseur_ia", FauxFournisseurIA(erreur=ErreurServiceIA("panne"))
    )
    r = api_eleve.post("/api/corrections/", {"texte_reponse": "x"})
    assert r.status_code == 503
    assert SoumissionCorrection.objects.get().statut == SoumissionCorrection.Statut.ERREUR
