"""
Adaptateur Gemini : implémente le port FournisseurIA du domaine.

Transition : il réutilise pour l'instant le client et la gestion
d'erreurs de core/services_ia.py. Quand tous les cas d'usage auront été
migrés, ce code sera déplacé ici et services_ia.py disparaîtra.
"""

from typing import Sequence

from google.genai import types

from core.domain.exceptions import ErreurServiceIA
from core.domain.ports import PieceJointe
from core.services_ia import MODELE_GEMINI, _get_client, _message_erreur_propre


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
