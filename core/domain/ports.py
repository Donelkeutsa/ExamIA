"""
PORTS : ce dont le domaine a besoin, décrit sans dire COMMENT c'est fait.

Les services dépendent de ces interfaces, jamais de Gemini directement.
Changer d'IA (OpenAI, Mistral, un faux fournisseur pour les tests...)
revient à écrire une nouvelle classe qui respecte ce contrat.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PieceJointe:
    """Fichier envoyé à l'IA avec le prompt (PDF du sujet, photo de copie...)."""

    donnees: bytes
    type_mime: str


class FournisseurIA(Protocol):
    def generer_texte(
        self,
        prompt: str,
        contexte: str = "",
        pieces_jointes: Sequence[PieceJointe] = (),
    ) -> str:
        """
        Envoie le prompt (et les éventuelles pièces jointes) à l'IA et
        renvoie le texte généré. Doit lever ErreurServiceIA en cas d'échec.
        `contexte` sert uniquement aux logs (ex. "explication").
        """
        ...


class EnvoyeurEmail(Protocol):
    def envoyer(self, destinataire: str, sujet: str, corps: str) -> None:
        """Envoie un e-mail. Lève une exception en cas d'échec."""
        ...
