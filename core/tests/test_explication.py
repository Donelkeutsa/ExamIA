"""Cas d'usage : expliquer une question (cache = maîtrise des coûts)."""

from core.domain.exceptions import ErreurServiceIA
from core.interface.views.explication import ExpliquerQuestionView
from core.models import InteractionIA


def test_premiere_explication_appelle_l_ia_puis_le_cache_sert(api, programme, faux_ia, monkeypatch):
    monkeypatch.setattr(ExpliquerQuestionView, "fournisseur_ia", faux_ia)
    q, bonne, fausse = programme["questions"][0]
    url = f"/api/questions/{q.id}/expliquer/"

    r1 = api.post(url, {"option_choisie_id": fausse.id}, format="json")
    assert r1.status_code == 200
    assert r1.json() == {"explication": "Réponse de test", "depuis_cache": False}
    assert 'L\'élève a répondu : "5"' in faux_ia.appels[0]["prompt"]

    r2 = api.post(url, format="json")
    assert r2.json()["depuis_cache"] is True
    assert len(faux_ia.appels) == 1  # pas de 2e appel à l'IA
    assert InteractionIA.objects.count() == 1


def test_question_inexistante_404(api, db):
    r = api.post("/api/questions/999999/expliquer/", format="json")
    assert r.status_code == 404
    assert r.json() == {"erreur": "Question 999999 introuvable."}


def test_ia_indisponible_503(api, programme, monkeypatch):
    from conftest import FauxFournisseurIA

    monkeypatch.setattr(
        ExpliquerQuestionView, "fournisseur_ia", FauxFournisseurIA(erreur=ErreurServiceIA("IA en panne"))
    )
    q = programme["questions"][0][0]
    r = api.post(f"/api/questions/{q.id}/expliquer/", format="json")
    assert r.status_code == 503
    assert r.json() == {"erreur": "IA en panne"}
