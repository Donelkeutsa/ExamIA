"""Couche DOMAINE : règles pures, aucune base de données ni réseau."""

import pytest

from core.domain.auth import normaliser_email, verifier_champs_obligatoires, verifier_mot_de_passe
from core.domain.exceptions import DonneesInvalides
from core.domain.prompts import (
    ContexteChatSujet,
    ContexteQuestion,
    ContexteSujet,
    MessageHistorique,
    OptionReponse,
    construire_prompt_chat,
    construire_prompt_correction,
    construire_prompt_explication,
    libelle_conversation,
)
from core.domain.quota import EtatQuota
from core.domain.scoring import calculer_note_sur_20


@pytest.mark.parametrize(
    "correctes, total, note",
    [(3, 3, 20), (0, 3, 0), (1, 3, 6.67), (5, 10, 10), (0, 0, 0)],
)
def test_note_sur_20(correctes, total, note):
    assert calculer_note_sur_20(correctes, total) == note


def test_quota_autorise_puis_bloque():
    assert EtatQuota(utilises=9, limite=10).autorise
    epuise = EtatQuota(utilises=10, limite=10)
    assert not epuise.autorise
    assert epuise.restant == 0
    assert EtatQuota(utilises=12, limite=10).restant == 0  # jamais négatif


def test_prompt_explication_signale_bonne_reponse_et_choix_eleve():
    ctx = ContexteQuestion(
        "Maths", "Terminale", "C", "2+2 ?",
        [OptionReponse("4", True), OptionReponse("5", False)],
    )
    prompt = construire_prompt_explication(ctx, option_choisie_texte="5")
    assert "professeur de Maths" in prompt and "série C" in prompt
    assert "- 4 (BONNE RÉPONSE)" in prompt
    assert "L'élève a répondu : \"5\"" in prompt


def test_prompt_correction_mentionne_pdf_et_photo():
    sujet = ContexteSujet("Maths", "Terminale", "C", "Normale", 2024, a_un_pdf=True)
    prompt = construire_prompt_correction(sujet, texte_reponse="x = 2", a_une_image=True)
    assert "Le PDF du sujet original est joint" in prompt
    assert "photo ci-jointe" in prompt
    assert "x = 2" in prompt
    assert "Le PDF" not in construire_prompt_correction(None, "x = 2")


def test_prompt_chat_inclut_historique_et_contexte():
    prompt = construire_prompt_chat(
        "Et la question 2 ?",
        historique=[MessageHistorique(True, "Aide-moi"), MessageHistorique(False, "Bien sûr")],
        sujet=ContexteChatSujet("SVT", "Première", "D", a_un_pdf=False),
    )
    assert "Élève : Aide-moi" in prompt and "Toi : Bien sûr" in prompt
    assert "sujet de SVT" in prompt
    assert prompt.endswith("Nouvelle question de l'élève : Et la question 2 ?")
    # une question précise a priorité sur le sujet
    assert "« Combien ? »" in construire_prompt_chat("?", enonce_question="Combien ?")


def test_libelle_conversation():
    assert libelle_conversation("Maths — 2024", None) == "Maths — 2024"
    assert libelle_conversation(None, "x" * 100) == "x" * 60
    assert libelle_conversation(None, None) == "Discussion libre"


def test_regles_des_comptes():
    assert normaliser_email("  Eleve@Test.CM ") == "eleve@test.cm"
    with pytest.raises(DonneesInvalides):
        verifier_champs_obligatoires("", "secret")
    with pytest.raises(DonneesInvalides):
        verifier_mot_de_passe("123")
    verifier_mot_de_passe("123456")  # 6 caractères : accepté
