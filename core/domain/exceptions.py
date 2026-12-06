"""Exceptions métier, indépendantes de Django et du fournisseur d'IA."""


class ErreurServiceIA(Exception):
    """Levée quand l'appel à l'IA échoue (clé manquante, quota, réseau...)."""


class RessourceIntrouvable(Exception):
    """Levée quand un objet demandé (question, sujet...) n'existe pas."""
