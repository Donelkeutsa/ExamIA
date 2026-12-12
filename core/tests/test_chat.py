"""Cas d'usage du chat : extraction du sujet, historique, quota, conversations."""

from django.test import override_settings

from core.interface.views.chat import ChatIAView
from core.models import InteractionIA, MessageChat


def test_premiere_ouverture_injecte_le_sujet_une_seule_fois(api_eleve, sujet_pdf, faux_ia, monkeypatch):
    faux_ia.reponse = "TEXTE DU SUJET"
    monkeypatch.setattr(ChatIAView, "fournisseur_ia", faux_ia)

    r = api_eleve.get(f"/api/chat/?sujet={sujet_pdf.id}")
    assert r.json()[0]["contenu"].startswith("📄 SUJET À TRAITER")
    sujet_pdf.refresh_from_db()
    assert sujet_pdf.contenu_extrait == "TEXTE DU SUJET"  # mis en cache sur le sujet

    api_eleve.get(f"/api/chat/?sujet={sujet_pdf.id}")
    assert len(faux_ia.appels) == 1  # extraction faite une seule fois


def test_envoyer_message_avec_historique(api_eleve, programme, faux_ia, monkeypatch):
    monkeypatch.setattr(ChatIAView, "fournisseur_ia", faux_ia)
    api_eleve.post("/api/chat/", {"message": "Bonjour"}, format="json")
    r = api_eleve.post("/api/chat/", {"message": "Et ensuite ?"}, format="json")

    assert r.status_code == 200
    assert r.json()["quota"]["utilises"] == 2
    assert "Élève : Bonjour" in faux_ia.appels[1]["prompt"]
    assert MessageChat.objects.count() == 4
    assert InteractionIA.objects.filter(type_interaction="QUESTION_LIBRE").count() == 2

    conversations = api_eleve.get("/api/chat/conversations/").json()
    assert conversations[0]["label"] == "Discussion libre"
    assert conversations[0]["nombre_messages"] == 4


def test_message_vide_et_quota(api_eleve, faux_ia, monkeypatch):
    monkeypatch.setattr(ChatIAView, "fournisseur_ia", faux_ia)
    assert api_eleve.post("/api/chat/", {}, format="json").status_code == 400
    with override_settings(QUOTA_IA_QUOTIDIEN=0):
        r = api_eleve.post("/api/chat/", {"message": "?"}, format="json")
        assert r.status_code == 429
        assert api_eleve.get("/api/quota/").json()["autorise"] is False
