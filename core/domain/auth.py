"""Règles métier des comptes élèves (sans Django)."""

from core.domain.exceptions import DonneesInvalides

LONGUEUR_MIN_MOT_DE_PASSE = 6
DUREE_VALIDITE_LIEN_SECONDES = 48 * 3600  # 48 heures


def normaliser_email(email: str | None) -> str:
    return (email or "").strip().lower()


def verifier_champs_obligatoires(email: str, mot_de_passe: str) -> None:
    if not email or not mot_de_passe:
        raise DonneesInvalides("email et password sont obligatoires.")


def verifier_mot_de_passe(mot_de_passe: str) -> None:
    if len(mot_de_passe) < LONGUEUR_MIN_MOT_DE_PASSE:
        raise DonneesInvalides(
            f"Le mot de passe doit faire au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères."
        )


def email_de_confirmation(lien: str) -> tuple[str, str]:
    """Renvoie (sujet, corps) de l'e-mail de confirmation."""
    return (
        "Confirme ton compte ExamIA",
        "Bienvenue sur ExamIA !\n\n"
        "Clique sur ce lien pour confirmer ton adresse email "
        f"et activer ton compte :\n{lien}\n\n"
        "Ce lien expire dans 48 heures.",
    )
