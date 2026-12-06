"""Cas d'usage : corriger la réponse d'un élève (texte et/ou photo) avec l'IA."""

from dataclasses import dataclass

from core.domain.exceptions import DonneesInvalides, ErreurServiceIA, QuotaDepasse
from core.domain.ports import FournisseurIA, PieceJointe
from core.domain.prompts import ContexteSujet, construire_prompt_correction
from core.domain.quota import EtatQuota
from core.models import InteractionIA, MessageChat, SoumissionCorrection, Sujet
from core.services.quota import etat_quota


@dataclass(frozen=True)
class ResultatCorrection:
    soumission_id: int
    correction: str
    quota: EtatQuota


def _contexte_sujet(sujet: Sujet | None) -> ContexteSujet | None:
    if sujet is None:
        return None
    return ContexteSujet(
        matiere=sujet.matiere.nom,
        classe=sujet.classe.nom,
        serie=sujet.serie.code,
        session=sujet.get_session_display(),
        annee=sujet.annee,
        a_un_pdf=bool(sujet.fichier_sujet),
    )


def _lire_pdf(sujet: Sujet | None) -> bytes | None:
    if not (sujet and sujet.fichier_sujet):
        return None
    try:
        sujet.fichier_sujet.open("rb")
        return sujet.fichier_sujet.read()
    finally:
        sujet.fichier_sujet.close()


def lister_corrections(user):
    """Corrections déjà obtenues par l'élève, de la plus récente à la plus ancienne."""
    return (
        SoumissionCorrection.objects.filter(user=user)
        .select_related("sujet", "sujet__matiere", "sujet__serie", "sujet__classe")
        .order_by("-date_creation")
    )


def corriger_reponse(
    user,
    fournisseur: FournisseurIA,
    texte_reponse: str | None = None,
    image=None,
    sujet_id=None,
) -> ResultatCorrection:
    """
    `image` est le fichier envoyé (UploadedFile Django) ou None.
    Lève DonneesInvalides, QuotaDepasse ou ErreurServiceIA.
    """
    if not texte_reponse and not image:
        raise DonneesInvalides("Fournis au moins une réponse texte ou une photo.")

    quota = etat_quota(user)
    if not quota.autorise:
        raise QuotaDepasse(quota)

    sujet = Sujet.objects.filter(id=sujet_id).first() if sujet_id else None

    soumission = SoumissionCorrection.objects.create(
        user=user, sujet=sujet, texte_reponse=texte_reponse, image=image
    )

    pieces = []
    pdf = _lire_pdf(sujet)
    if pdf:
        pieces.append(PieceJointe(pdf, "application/pdf"))
    if image:
        image.seek(0)
        pieces.append(PieceJointe(image.read(), image.content_type or "image/jpeg"))

    prompt = construire_prompt_correction(
        sujet=_contexte_sujet(sujet),
        texte_reponse=texte_reponse,
        a_une_image=bool(image),
    )

    try:
        correction = fournisseur.generer_texte(
            prompt, contexte="correction", pieces_jointes=pieces
        )
    except ErreurServiceIA:
        soumission.statut = SoumissionCorrection.Statut.ERREUR
        soumission.save(update_fields=["statut"])
        raise

    soumission.correction_ia = correction
    soumission.statut = SoumissionCorrection.Statut.TERMINEE
    soumission.save(update_fields=["correction_ia", "statut"])

    InteractionIA.objects.create(
        user=user,
        type_interaction=InteractionIA.TypeInteraction.CORRECTION,
        prompt=prompt,
        reponse=correction,
    )

    # La correction apparaît aussi dans le fil de discussion unifié du sujet,
    # pour que l'élève n'ait pas deux historiques séparés.
    MessageChat.objects.create(
        user=user, sujet=sujet, role=MessageChat.Role.ELEVE,
        contenu=texte_reponse or "[Photo de ma réponse envoyée pour correction]",
    )
    MessageChat.objects.create(
        user=user, sujet=sujet, role=MessageChat.Role.IA, contenu=correction,
    )

    return ResultatCorrection(soumission.id, correction, etat_quota(user))
