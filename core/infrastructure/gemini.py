"""
Adaptateur Gemini : implémente le port FournisseurIA du domaine.

Transition : il réutilise pour l'instant le client et la gestion
d'erreurs de core/services_ia.py. Quand tous les cas d'usage auront été
migrés, ce code sera déplacé ici et services_ia.py disparaîtra.
"""

from core.domain.exceptions import ErreurServiceIA
from core.services_ia import MODELE_GEMINI, _get_client, _message_erreur_propre


class FournisseurGemini:
    def generer_texte(self, prompt: str, contexte: str = "") -> str:
        client = _get_client()
        try:
            reponse = client.models.generate_content(
                model=MODELE_GEMINI,
                contents=prompt,
            )
            return reponse.text.strip()
        except ErreurServiceIA:
            raise
        except Exception as exc:  # noqa: BLE001 — toute erreur du SDK
            raise ErreurServiceIA(_message_erreur_propre(exc, contexte)) from exc
