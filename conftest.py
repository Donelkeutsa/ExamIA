"""Fixtures partagées par tous les tests."""

import pytest
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from rest_framework.test import APIClient

from core.models import Classe, Matiere, Question, Quiz, ReponseOption, Serie, Sujet


class FauxFournisseurIA:
    """Remplace Gemini : réponse prévisible, aucun appel réseau, appels enregistrés."""

    def __init__(self, reponse="Réponse de test", erreur=None):
        self.reponse = reponse
        self.erreur = erreur
        self.appels = []

    def generer_texte(self, prompt, contexte="", pieces_jointes=()):
        self.appels.append({"prompt": prompt, "contexte": contexte, "pieces": list(pieces_jointes)})
        if self.erreur:
            raise self.erreur
        return self.reponse


@pytest.fixture
def faux_ia():
    return FauxFournisseurIA()


@pytest.fixture
def eleve(db):
    return User.objects.create_user(
        username="eleve@test.cm", email="eleve@test.cm", password="secret123"
    )


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def api_eleve(api, eleve):
    api.force_authenticate(user=eleve)
    return api


@pytest.fixture
def programme(db):
    """Une classe, une série, une matière et un quiz de 3 questions (bonne réponse = « 4 »)."""
    classe = Classe.objects.create(code="TLE", nom="Terminale")
    serie = Serie.objects.create(code="C", nom="Série C")
    matiere = Matiere.objects.create(code="MATHS", nom="Mathématiques")
    quiz = Quiz.objects.create(
        titre="Quiz Maths", type=Quiz.TypeQuiz.choices[0][0],
        matiere=matiere, classe=classe, serie=serie,
    )
    questions = []
    for i in range(3):
        q = Question.objects.create(quiz=quiz, enonce=f"Combien font 2+2 ? ({i})", ordre=i)
        bonne = ReponseOption.objects.create(question=q, texte="4", est_correcte=True)
        fausse = ReponseOption.objects.create(question=q, texte="5", est_correcte=False)
        questions.append((q, bonne, fausse))
    return {"classe": classe, "serie": serie, "matiere": matiere, "quiz": quiz, "questions": questions}


@pytest.fixture
def sujet_pdf(programme):
    sujet = Sujet(
        classe=programme["classe"], serie=programme["serie"], matiere=programme["matiere"],
        session=Sujet.Session.choices[0][0], annee=2024,
    )
    sujet.fichier_sujet.save("sujet.pdf", ContentFile(b"%PDF-1.4 faux sujet"), save=True)
    return sujet
