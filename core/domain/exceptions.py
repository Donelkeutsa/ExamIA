"""Exceptions métier, indépendantes de Django et du fournisseur d'IA."""


class ErreurServiceIA(Exception):
    """Levée quand l'appel à l'IA échoue (clé manquante, quota, réseau...)."""


class RessourceIntrouvable(Exception):
    """Levée quand un objet demandé (question, sujet...) n'existe pas."""


class DonneesInvalides(Exception):
    """Levée quand les données envoyées par l'élève sont incomplètes."""


class QuotaDepasse(Exception):
    """Levée quand l'élève a utilisé toutes ses demandes IA du jour."""

    def __init__(self, etat):
        self.etat = etat
        super().__init__(
            f"Quota quotidien atteint ({etat.utilises}/{etat.limite}). Réessaie demain."
        )


class IdentifiantsInvalides(Exception):
    """Email ou mot de passe incorrect."""


class EmailNonConfirme(Exception):
    """Le mot de passe est bon, mais l'adresse email n'a pas encore été confirmée."""


class ErreurEnvoiEmail(Exception):
    """L'e-mail de confirmation n'a pas pu être envoyé."""


class LienExpire(Exception):
    """Le lien de confirmation est trop ancien."""


class LienInvalide(Exception):
    """Le lien de confirmation a été modifié ou n'est pas reconnu."""
