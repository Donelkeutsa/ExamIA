"""Cas d'usage : expliquer une question de quiz avec l'IA."""

from dataclasses import dataclass

from core.domain.exceptions import RessourceIntrouvable
from core.domain.ports import FournisseurIA
from core.domain.prompts import (
    ContexteQuestion,
    OptionReponse,
    construire_prompt_explication,
)
from core.models import InteractionIA, Question, ReponseOption


@dataclass(frozen=True)
class ResultatExplication:
    explication: str
    depuis_cache: bool


def _contexte_depuis_modele(question: Question) -> ContexteQuestion:
    """Convertit le modèle Django en objet simple pour le domaine."""
    return ContexteQuestion(
        matiere=question.quiz.matiere.nom,
        classe=question.quiz.classe.nom,
        serie=question.quiz.serie.code,
        enonce=question.enonce,
        options=[
            OptionReponse(texte=opt.texte, est_correcte=opt.est_correcte)
            for opt in question.options.all()
        ],
    )


def expliquer_question(
    question_id: int,
    fournisseur: FournisseurIA,
    option_choisie_id: int | None = None,
) -> ResultatExplication:
    """
    Renvoie l'explication d'une question.

    Maîtrise des coûts : une explication déjà générée est stockée sur
    Question.explication et renvoyée SANS rappeler l'IA. Chaque question
    n'est donc expliquée par l'IA qu'une seule fois au total.

    Lève RessourceIntrouvable si la question n'existe pas,
    ErreurServiceIA si l'IA échoue.
    """
    question = (
        Question.objects.select_related("quiz__matiere", "quiz__classe", "quiz__serie")
        .filter(pk=question_id)
        .first()
    )
    if question is None:
        raise RessourceIntrouvable(f"Question {question_id} introuvable.")

    # 1. Déjà en cache ?
    if question.explication:
        return ResultatExplication(question.explication, depuis_cache=True)

    # 2. Option choisie par l'élève (facultative)
    option_choisie_texte = None
    if option_choisie_id:
        option = ReponseOption.objects.filter(
            id=option_choisie_id, question=question
        ).first()
        if option:
            option_choisie_texte = option.texte

    # 3. Règle métier (domaine) + appel IA (port)
    prompt = construire_prompt_explication(
        _contexte_depuis_modele(question), option_choisie_texte
    )
    explication = fournisseur.generer_texte(prompt, contexte="explication")

    # 4. Cache permanent + traçabilité de l'appel
    question.explication = explication
    question.save(update_fields=["explication"])
    InteractionIA.objects.create(question=question, prompt=prompt, reponse=explication)

    return ResultatExplication(explication, depuis_cache=False)
