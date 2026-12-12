"""
Adaptateur Gemini (Google) : tout ce qui parle au SDK `google-genai`
est ici, et nulle part ailleurs dans le projet.

- FournisseurGemini implémente le port FournisseurIA du domaine
  (explications, corrections, chat, extraction de sujets).
- generer_quiz_depuis_sujet() sert à la commande d'administration
  `generer_quiz_ia` (génération de quiz en lot).

Utilise le SDK `google-genai` — PAS l'ancien `google-generativeai`,
officiellement déprécié par Google.
"""

import json
import logging
import os
from collections.abc import Sequence

from django.conf import settings
from google import genai
from google.genai import types

from core.domain.exceptions import ErreurServiceIA
from core.domain.ports import PieceJointe

MODELE_GEMINI = "gemini-3.6-flash"  # gemini-2.5-flash a été retiré pour les nouveaux comptes (message d'erreur Google, sept. 2026)

logger = logging.getLogger(__name__)


def _message_erreur_propre(exc, contexte=""):
    """
    Traduit une exception technique (souvent un gros bloc JSON brut
    renvoyé par le SDK Gemini) en message court et compréhensible côté
    élève. Le détail technique complet part dans les logs serveur —
    jamais dans la réponse à l'app, qui l'afficherait telle quelle.
    """
    logger.error("Échec appel Gemini (%s) : %s", contexte, exc)
    texte = str(exc)
    if "RESOURCE_EXHAUSTED" in texte or "429" in texte:
        return (
            "Le service IA a atteint sa limite d'utilisation pour le "
            "moment. Réessaie un peu plus tard."
        )
    if "UNAVAILABLE" in texte or "503" in texte:
        return (
            "Le service IA est temporairement surchargé. Réessaie dans "
            "quelques instants."
        )
    if "DEADLINE" in texte or "timeout" in texte.lower():
        return "Le service IA a mis trop de temps à répondre. Réessaie."
    return "Le service IA est momentanément indisponible. Réessaie plus tard."


def _get_client():
    api_key = getattr(settings, "GEMINI_API_KEY", None) or os.environ.get(
        "GEMINI_API_KEY"
    )
    if not api_key or api_key == "COLLE_TA_CLE_GEMINI_ICI":
        raise ErreurServiceIA(
            "GEMINI_API_KEY n'est pas configurée (dans settings.py ou "
            "en variable d'environnement)."
        )
    return genai.Client(api_key=api_key)


class FournisseurGemini:
    def generer_texte(
        self,
        prompt: str,
        contexte: str = "",
        pieces_jointes: Sequence[PieceJointe] = (),
    ) -> str:
        client = _get_client()
        contenu = [prompt] + [
            types.Part.from_bytes(data=p.donnees, mime_type=p.type_mime)
            for p in pieces_jointes
        ]
        try:
            reponse = client.models.generate_content(
                model=MODELE_GEMINI,
                contents=contenu if pieces_jointes else prompt,
            )
            return reponse.text.strip()
        except ErreurServiceIA:
            raise
        except Exception as exc:  # noqa: BLE001 — toute erreur du SDK
            raise ErreurServiceIA(_message_erreur_propre(exc, contexte)) from exc


# ------------------------------------------------------------
# GÉNÉRATION DE QUIZ (commande d'administration)
# ------------------------------------------------------------

def generer_quiz_depuis_sujet(sujet_pdf_bytes, sujet=None):
    """
    Génère un jeu de questions à choix multiples à partir du PDF d'un
    sujet, sous forme de JSON structuré.

    [sujet] (optionnel mais fortement recommandé) : l'objet Sujet
    d'origine — sert à donner à l'IA le contexte classe/série/matière
    exact, pour calibrer le niveau et la pertinence des questions
    (ex : une question de Maths série C n'a pas le même niveau
    attendu qu'en série A4).

    Renvoie une liste de dicts {enonce, options (4), index_correct,
    explication}. Lève ErreurServiceIA si l'appel échoue, ou
    ValueError si la réponse ne respecte pas le format attendu (dans
    les deux cas, à l'appelant de décider de sauter ce sujet et
    continuer avec le suivant plutôt que d'interrompre tout un lot).
    """
    client = _get_client()

    contexte = ""
    if sujet:
        contexte = (
            f"Contexte précis : {sujet.matiere.nom}, {sujet.classe.nom} "
            f"série {sujet.serie.code}, session {sujet.get_session_display()} "
            f"{sujet.annee}. Calibre le niveau de difficulté et le "
            f"vocabulaire des questions pour CETTE classe et CETTE série "
            f"précisément (le niveau attendu diffère par exemple entre "
            f"Première et Terminale, ou entre une série littéraire et "
            f"une série scientifique).\n\n"
        )

    prompt = (
        "Tu es un enseignant camerounais qui prépare des questions à "
        "choix multiples à partir d'une épreuve d'examen "
        "(Probatoire/Baccalauréat).\n\n"
        f"{contexte}"
        "Lis le PDF du sujet ci-joint et génère entre 4 et 8 questions "
        "à choix multiples qui testent la compréhension des notions "
        "abordées dans ce sujet (pas forcément les questions exactes "
        "de l'épreuve elle-même, mais du même niveau et sur les mêmes "
        "thèmes).\n\n"
        "Réponds UNIQUEMENT avec un objet JSON valide, sans texte "
        "avant ni après, au format exact suivant :\n"
        '{"questions": [{"enonce": "...", "options": ["...", "...", '
        '"...", "..."], "index_correct": 0, "explication": "..."}]}\n\n'
        "Contraintes strictes : exactement 4 options par question, "
        "index_correct est un entier entre 0 et 3 (indice de la bonne "
        "réponse dans le tableau options), explication en 1 à 2 "
        "phrases, le tout entièrement en français."
    )
    contenu = [
        prompt,
        types.Part.from_bytes(data=sujet_pdf_bytes, mime_type="application/pdf"),
    ]
    try:
        reponse = client.models.generate_content(
            model=MODELE_GEMINI,
            contents=contenu,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        texte = reponse.text.strip()
    except Exception as exc:  # noqa: BLE001
        raise ErreurServiceIA(
            f"Échec de l'appel à Gemini (génération quiz) : {exc}"
        ) from exc

    try:
        data = json.loads(texte)
        questions = data["questions"]
        if not isinstance(questions, list) or not questions:
            raise ValueError("Aucune question dans la réponse IA.")
        for q in questions:
            if len(q.get("options", [])) != 4:
                raise ValueError(f"Une question n'a pas 4 options : {q}")
            if not (0 <= q.get("index_correct", -1) <= 3):
                raise ValueError(f"index_correct invalide : {q}")
        return questions
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(
            f"Réponse IA mal formée ({exc}). Début de la réponse reçue : "
            f"{texte[:300]!r}"
        ) from exc
