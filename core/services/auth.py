"""Cas d'usage des comptes élèves : inscription, confirmation, connexion, déconnexion."""

from collections.abc import Callable

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.core.validators import validate_email
from rest_framework.authtoken.models import Token

from core.domain.auth import (
    DUREE_VALIDITE_LIEN_SECONDES,
    email_de_confirmation,
    normaliser_email,
    verifier_champs_obligatoires,
    verifier_mot_de_passe,
)
from core.domain.exceptions import (
    DonneesInvalides,
    EmailNonConfirme,
    ErreurEnvoiEmail,
    IdentifiantsInvalides,
    LienExpire,
    LienInvalide,
    RessourceIntrouvable,
)
from core.domain.ports import EnvoyeurEmail

_signataire = TimestampSigner(salt="verification-email-examia")


def inscrire(
    email: str,
    mot_de_passe: str,
    envoyeur: EnvoyeurEmail,
    construire_lien: Callable[[str], str],
) -> str:
    """
    Crée le compte DÉSACTIVÉ et envoie le lien de confirmation.
    `construire_lien(code)` transforme le code signé en URL complète
    (c'est l'interface HTTP qui sait construire l'URL).
    Renvoie l'email normalisé.
    """
    email = normaliser_email(email)
    verifier_champs_obligatoires(email, mot_de_passe)
    try:
        validate_email(email)
    except ValidationError:
        raise DonneesInvalides("Adresse email invalide.") from None
    verifier_mot_de_passe(mot_de_passe)

    if User.objects.filter(username=email).exists():
        raise DonneesInvalides("Un compte existe déjà avec cet email.")

    user = User.objects.create_user(
        username=email, email=email, password=mot_de_passe, is_active=False
    )
    sujet, corps = email_de_confirmation(construire_lien(_signataire.sign(str(user.id))))
    try:
        envoyeur.envoyer(email, sujet, corps)
    except Exception as exc:  # noqa: BLE001
        # On supprime le compte plutôt que de laisser un élève bloqué
        # avec un compte qu'il ne pourra jamais valider.
        user.delete()
        raise ErreurEnvoiEmail(f"Échec de l'envoi de l'email de confirmation : {exc}") from exc
    return email


def confirmer_email(code_signe: str) -> None:
    """Active le compte. Lève LienExpire, LienInvalide ou RessourceIntrouvable."""
    try:
        user_id = int(_signataire.unsign(code_signe, max_age=DUREE_VALIDITE_LIEN_SECONDES))
    except SignatureExpired:
        raise LienExpire() from None
    except BadSignature:
        raise LienInvalide() from None

    user = User.objects.filter(id=user_id).first()
    if not user:
        raise RessourceIntrouvable("Compte introuvable.")
    if not user.is_active:
        user.is_active = True
        user.save(update_fields=["is_active"])


def connecter(email: str, mot_de_passe: str) -> tuple[str, str]:
    """Renvoie (jeton, email). Lève DonneesInvalides, EmailNonConfirme ou IdentifiantsInvalides."""
    email = normaliser_email(email)
    verifier_champs_obligatoires(email, mot_de_passe)

    user = authenticate(username=email, password=mot_de_passe)
    if not user:
        # authenticate() renvoie None aussi pour un compte désactivé :
        # on distingue ce cas pour donner un message utile à l'élève.
        compte = User.objects.filter(username=email).first()
        if compte and not compte.is_active and compte.check_password(mot_de_passe):
            raise EmailNonConfirme(
                "Confirme d'abord ton adresse email — vérifie ta boîte mail (et tes spams)."
            )
        raise IdentifiantsInvalides("Email ou mot de passe incorrect.")

    jeton, _ = Token.objects.get_or_create(user=user)
    return jeton.key, user.email


def deconnecter(user) -> None:
    """Supprime le jeton côté serveur : il ne pourra plus jamais être réutilisé."""
    user.auth_token.delete()
