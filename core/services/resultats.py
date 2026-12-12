"""Cas d'usage : enregistrer le résultat d'un quiz et révéler les bonnes réponses."""

from dataclasses import dataclass

from django.db import transaction

from core.domain.exceptions import DonneesInvalides, RessourceIntrouvable
from core.domain.scoring import calculer_note_sur_20
from core.models import (
    Classe,
    Matiere,
    Question,
    Quiz,
    ReponseOption,
    ReponseUtilisateur,
    Resultat,
    Serie,
)


@dataclass(frozen=True)
class CorrectionQuestion:
    question_id: int
    option_choisie_id: int | None
    correcte: bool
    bonne_option_id: int | None
    bonne_option_texte: str | None
    explication: str | None


@dataclass(frozen=True)
class ResultatQuiz:
    resultat_id: int
    score: float
    nombre_questions: int
    nombre_correctes: int
    corrections: list[CorrectionQuestion]


def _cible_de_la_session(quiz_id, classe_id, serie_id, matiere_id):
    """Mode « quiz précis » (quiz_id) ou mode « lot mélangé » (classe+série+matière)."""
    if quiz_id:
        quiz = Quiz.objects.filter(id=quiz_id).first()
        if not quiz:
            raise RessourceIntrouvable("Quiz introuvable.")
        return quiz, quiz.classe, quiz.serie, quiz.matiere

    if not all([classe_id, serie_id, matiere_id]):
        raise DonneesInvalides("Fournis soit quiz_id, soit classe_id+serie_id+matiere_id.")
    classe = Classe.objects.filter(id=classe_id).first()
    serie = Serie.objects.filter(id=serie_id).first()
    matiere = Matiere.objects.filter(id=matiere_id).first()
    if not all([classe, serie, matiere]):
        raise DonneesInvalides("classe_id, serie_id ou matiere_id invalide.")
    return None, classe, serie, matiere


def soumettre_resultat(
    user, reponses, quiz_id=None, classe_id=None, serie_id=None, matiere_id=None
) -> ResultatQuiz:
    """
    `reponses` : [{"question_id": 12, "option_id": 34 ou None}, ...]
    Lève DonneesInvalides (400) ou RessourceIntrouvable (404).
    """
    if not reponses or not isinstance(reponses, list):
        raise DonneesInvalides("reponses est obligatoire et doit être une liste.")

    quiz, classe, serie, matiere = _cible_de_la_session(
        quiz_id, classe_id, serie_id, matiere_id
    )

    corrections, a_creer, nombre_correctes = [], [], 0
    for item in reponses:
        question_id, option_id = item.get("question_id"), item.get("option_id")

        question = Question.objects.filter(id=question_id).first()
        if not question:
            raise DonneesInvalides(f"Question {question_id} introuvable.")

        option = None
        if option_id:
            option = ReponseOption.objects.filter(id=option_id, question=question).first()
            if not option:
                raise DonneesInvalides(
                    f"L'option {option_id} n'appartient pas à la question {question_id}."
                )

        correcte = bool(option and option.est_correcte)
        nombre_correctes += correcte
        bonne = question.options.filter(est_correcte=True).first()

        a_creer.append(
            ReponseUtilisateur(question=question, option_choisie=option, est_correcte=correcte)
        )
        corrections.append(
            CorrectionQuestion(
                question_id=question.id,
                option_choisie_id=option.id if option else None,
                correcte=correcte,
                bonne_option_id=bonne.id if bonne else None,
                bonne_option_texte=bonne.texte if bonne else None,
                explication=question.explication,
            )
        )

    nombre_questions = len(reponses)
    score = calculer_note_sur_20(nombre_correctes, nombre_questions)

    # Tout ou rien : un résultat n'est jamais enregistré sans ses réponses.
    with transaction.atomic():
        resultat = Resultat.objects.create(
            user=user, quiz=quiz, classe=classe, serie=serie, matiere=matiere,
            score=score, nombre_questions=nombre_questions,
            nombre_correctes=nombre_correctes, termine=True,
        )
        for r in a_creer:
            r.resultat = resultat
        ReponseUtilisateur.objects.bulk_create(a_creer)

    return ResultatQuiz(resultat.id, float(score), nombre_questions, nombre_correctes, corrections)


def lister_resultats(user):
    return (
        Resultat.objects.filter(user=user)
        .select_related("quiz", "matiere", "serie", "classe")
        .order_by("-date_passage")
    )
