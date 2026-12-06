"""Cas d'usage du chat IA : historique, envoi d'un message, liste des conversations."""

from dataclasses import dataclass

from django.db.models import Count, Max

from core.domain.exceptions import DonneesInvalides, ErreurServiceIA, QuotaDepasse
from core.domain.ports import FournisseurIA, PieceJointe
from core.domain.prompts import (
    PROMPT_EXTRACTION_SUJET,
    ContexteChatSujet,
    MessageHistorique,
    construire_prompt_chat,
    libelle_conversation,
)
from core.domain.quota import EtatQuota
from core.models import InteractionIA, MessageChat, Question, Sujet
from core.services.quota import etat_quota

NB_MESSAGES_HISTORIQUE = 10  # nombre de messages passés inclus comme contexte


@dataclass(frozen=True)
class ReponseChat:
    reponse: str
    quota: EtatQuota


@dataclass(frozen=True)
class Conversation:
    sujet_id: int | None
    question_id: int | None
    label: str
    dernier_message: str
    date_dernier_message: object
    nombre_messages: int


def _lire_pdf(sujet):
    if not (sujet and sujet.fichier_sujet):
        return None
    try:
        sujet.fichier_sujet.open("rb")
        return sujet.fichier_sujet.read()
    finally:
        sujet.fichier_sujet.close()


def _libelle_sujet(sujet):
    return (
        f"{sujet.matiere.nom} — {sujet.get_session_display()} "
        f"{sujet.annee} ({sujet.serie.code})"
    )


def historique_conversation(user, fournisseur: FournisseurIA, sujet_id=None, question_id=None):
    """
    Messages d'un fil (sujet/question, ou fil « libre »).

    À la première ouverture d'un fil lié à un sujet, le texte du sujet est
    injecté comme premier message. Ce texte est extrait UNE fois par l'IA
    puis mis en cache sur Sujet.contenu_extrait (jamais une fois par élève).
    """
    messages = list(
        MessageChat.objects.filter(
            user=user, sujet_id=sujet_id or None, question_id=question_id or None
        )
    )
    if not sujet_id or messages:
        return messages

    sujet = Sujet.objects.filter(id=sujet_id).first()
    if not (sujet and sujet.fichier_sujet):
        return messages

    if not sujet.contenu_extrait:
        try:
            sujet.contenu_extrait = fournisseur.generer_texte(
                PROMPT_EXTRACTION_SUJET,
                contexte="extraction sujet",
                pieces_jointes=[PieceJointe(_lire_pdf(sujet), "application/pdf")],
            )
            sujet.save(update_fields=["contenu_extrait"])
        except ErreurServiceIA:
            return messages  # on n'injecte rien si l'extraction échoue

    if sujet.contenu_extrait:
        messages = [
            MessageChat.objects.create(
                user=user,
                sujet_id=sujet_id,
                question_id=question_id or None,
                role=MessageChat.Role.IA,
                contenu=f"📄 SUJET À TRAITER :\n\n{sujet.contenu_extrait}",
            )
        ]
    return messages


def envoyer_message(
    user, fournisseur: FournisseurIA, message, sujet_id=None, question_id=None
) -> ReponseChat:
    """Lève DonneesInvalides, QuotaDepasse ou ErreurServiceIA."""
    if not message:
        raise DonneesInvalides("message est obligatoire.")

    quota = etat_quota(user)
    if not quota.autorise:
        raise QuotaDepasse(quota)

    sujet = Sujet.objects.filter(id=sujet_id).first() if sujet_id else None
    question = Question.objects.filter(id=question_id).first() if question_id else None

    derniers = list(
        MessageChat.objects.filter(user=user, sujet=sujet, question=question)
        .order_by("-date_creation")[:NB_MESSAGES_HISTORIQUE]
    )[::-1]

    prompt = construire_prompt_chat(
        message,
        historique=[
            MessageHistorique(m.role == MessageChat.Role.ELEVE, m.contenu) for m in derniers
        ],
        sujet=ContexteChatSujet(
            matiere=sujet.matiere.nom,
            classe=sujet.classe.nom,
            serie=sujet.serie.code,
            a_un_pdf=bool(sujet.fichier_sujet),
        )
        if sujet
        else None,
        enonce_question=question.enonce if question else None,
    )

    pdf = _lire_pdf(sujet)
    reponse = fournisseur.generer_texte(
        prompt,
        contexte="chat",
        pieces_jointes=[PieceJointe(pdf, "application/pdf")] if pdf else (),
    )

    for role, contenu in ((MessageChat.Role.ELEVE, message), (MessageChat.Role.IA, reponse)):
        MessageChat.objects.create(
            user=user, sujet=sujet, question=question, role=role, contenu=contenu
        )
    InteractionIA.objects.create(
        user=user,
        type_interaction=InteractionIA.TypeInteraction.QUESTION_LIBRE,
        question=question,
        prompt=prompt,
        reponse=reponse,
    )
    return ReponseChat(reponse, etat_quota(user))


def lister_conversations(user) -> list[Conversation]:
    """Un fil par combinaison sujet+question, du plus récent au plus ancien."""
    groupes = (
        MessageChat.objects.filter(user=user)
        .values("sujet_id", "question_id")
        .annotate(dernier_message_date=Max("date_creation"), nombre_messages=Count("id"))
        .order_by("-dernier_message_date")
    )

    conversations = []
    for g in groupes:
        sujet = (
            Sujet.objects.select_related("matiere", "serie").filter(id=g["sujet_id"]).first()
            if g["sujet_id"]
            else None
        )
        question = (
            Question.objects.filter(id=g["question_id"]).first() if g["question_id"] else None
        )
        dernier = (
            MessageChat.objects.filter(
                user=user, sujet_id=g["sujet_id"], question_id=g["question_id"]
            )
            .order_by("-date_creation")
            .first()
        )
        conversations.append(
            Conversation(
                sujet_id=g["sujet_id"],
                question_id=g["question_id"],
                label=libelle_conversation(
                    _libelle_sujet(sujet) if sujet else None,
                    question.enonce if question else None,
                ),
                dernier_message=dernier.contenu[:80] if dernier else "",
                date_dernier_message=g["dernier_message_date"],
                nombre_messages=g["nombre_messages"],
            )
        )
    return conversations
