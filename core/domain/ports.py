"""
PORTS : ce dont le domaine a besoin, décrit sans dire COMMENT c'est fait.

Les services dépendent de ces interfaces, jamais de Gemini directement.
Changer d'IA (OpenAI, Mistral, un faux fournisseur pour les tests...)
revient à écrire une nouvelle classe qui respecte ce contrat.
"""

from typing import Protocol


class FournisseurIA(Protocol):
    def generer_texte(self, prompt: str, contexte: str = "") -> str:
        """
        Envoie le prompt à l'IA et renvoie le texte généré.
        Doit lever ErreurServiceIA en cas d'échec.
        `contexte` sert uniquement aux logs (ex. "explication").
        """
        ...
