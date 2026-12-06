"""Adaptateur Gemini : testé SANS réseau, en remplaçant le client du SDK."""

import json
from types import SimpleNamespace

import pytest

from core.domain.exceptions import ErreurServiceIA
from core.domain.ports import PieceJointe
from core.infrastructure import gemini


class FauxClient:
    def __init__(self, texte=None, erreur=None):
        self.models = self
        self.texte, self.erreur, self.appels = texte, erreur, []

    def generate_content(self, model, contents, config=None):
        self.appels.append(contents)
        if self.erreur:
            raise self.erreur
        return SimpleNamespace(text=self.texte)


def test_generer_texte_avec_pieces_jointes(monkeypatch):
    client = FauxClient(texte="  Bonne réponse  ")
    monkeypatch.setattr(gemini, "_get_client", lambda: client)
    texte = gemini.FournisseurGemini().generer_texte(
        "prompt", pieces_jointes=[PieceJointe(b"%PDF", "application/pdf")]
    )
    assert texte == "Bonne réponse"
    assert len(client.appels[0]) == 2  # prompt + PDF


@pytest.mark.parametrize(
    "erreur_sdk, message",
    [("429 RESOURCE_EXHAUSTED", "limite"), ("503 UNAVAILABLE", "surchargé"), ("DEADLINE", "trop de temps"), ("autre", "indisponible")],
)
def test_erreurs_traduites_pour_l_eleve(monkeypatch, erreur_sdk, message):
    monkeypatch.setattr(gemini, "_get_client", lambda: FauxClient(erreur=Exception(erreur_sdk)))
    with pytest.raises(ErreurServiceIA, match=message):
        gemini.FournisseurGemini().generer_texte("prompt")


def test_cle_absente(settings, monkeypatch):
    # _get_client() lit aussi la variable d'environnement, que load_dotenv()
    # a remplie depuis .env sur le PC du développeur : on la retire pour ce test.
    settings.GEMINI_API_KEY = ""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ErreurServiceIA, match="GEMINI_API_KEY"):
        gemini._get_client()


def test_generation_de_quiz_valide_et_invalide(monkeypatch, sujet_pdf):
    question = {"enonce": "Q", "options": ["a", "b", "c", "d"], "index_correct": 1, "explication": "car"}
    monkeypatch.setattr(gemini, "_get_client", lambda: FauxClient(texte=json.dumps({"questions": [question]})))
    assert gemini.generer_quiz_depuis_sujet(b"%PDF", sujet=sujet_pdf) == [question]

    monkeypatch.setattr(gemini, "_get_client", lambda: FauxClient(texte="pas du json"))
    with pytest.raises(ValueError):
        gemini.generer_quiz_depuis_sujet(b"%PDF")

    question_3_options = {**question, "options": ["a", "b", "c"]}
    monkeypatch.setattr(gemini, "_get_client", lambda: FauxClient(texte=json.dumps({"questions": [question_3_options]})))
    with pytest.raises(ValueError):
        gemini.generer_quiz_depuis_sujet(b"%PDF")
