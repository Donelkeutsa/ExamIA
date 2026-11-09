from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Classe,
    Matiere,
    Question,
    Quiz,
    ReponseOption,
    ReponseUtilisateur,
    Resultat,
    Serie,
)


class SoumettreResultatView(APIView):
    """
    POST /api/resultats/ — nécessite un compte.
    Corps JSON :
      {
        "quiz_id": <int>,                          # mode quiz précis
        # OU, pour le mode "lot mélangé" par matière :
        "classe_id": <int>, "serie_id": <int>, "matiere_id": <int>,
        "reponses": [
          {"question_id": 12, "option_id": 34},    # option_id null si l'élève
          {"question_id": 13, "option_id": null},  # a passé la question
          ...
        ]
      }

    Calcule le score (note sur 20), enregistre chaque réponse, et
    révèle enfin la bonne réponse par question — en toute sécurité,
    puisque l'élève vient de répondre (avant ça, ReponseOptionSerializer
    masque volontairement est_correcte).

    GET /api/resultats/
    Historique des résultats du compte connecté, du plus récent au
    plus ancien.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        reponses_brutes = request.data.get("reponses")
        if not reponses_brutes or not isinstance(reponses_brutes, list):
            return Response(
                {"erreur": "reponses est obligatoire et doit être une liste."},
                status=400,
            )

        quiz = None
        quiz_id = request.data.get("quiz_id")
        if quiz_id:
            quiz = Quiz.objects.filter(id=quiz_id).first()
            if not quiz:
                return Response({"erreur": "Quiz introuvable."}, status=404)

        classe = serie = matiere = None
        if not quiz:
            classe_id = request.data.get("classe_id")
            serie_id = request.data.get("serie_id")
            matiere_id = request.data.get("matiere_id")
            if not all([classe_id, serie_id, matiere_id]):
                return Response(
                    {
                        "erreur": (
                            "Fournis soit quiz_id, soit classe_id+serie_id+"
                            "matiere_id."
                        )
                    },
                    status=400,
                )
            classe = Classe.objects.filter(id=classe_id).first()
            serie = Serie.objects.filter(id=serie_id).first()
            matiere = Matiere.objects.filter(id=matiere_id).first()
            if not all([classe, serie, matiere]):
                return Response(
                    {"erreur": "classe_id, serie_id ou matiere_id invalide."},
                    status=400,
                )

        corrections = []
        nombre_correctes = 0
        reponses_a_creer = []

        for item in reponses_brutes:
            question_id = item.get("question_id")
            option_id = item.get("option_id")

            question = Question.objects.filter(id=question_id).first()
            if not question:
                return Response(
                    {"erreur": f"Question {question_id} introuvable."}, status=400
                )

            option_choisie = None
            if option_id:
                option_choisie = ReponseOption.objects.filter(
                    id=option_id, question=question
                ).first()
                if not option_choisie:
                    return Response(
                        {
                            "erreur": (
                                f"L'option {option_id} n'appartient pas à la "
                                f"question {question_id}."
                            )
                        },
                        status=400,
                    )

            correcte = bool(option_choisie and option_choisie.est_correcte)
            if correcte:
                nombre_correctes += 1

            bonne_option = question.options.filter(est_correcte=True).first()

            reponses_a_creer.append(
                ReponseUtilisateur(
                    question=question,
                    option_choisie=option_choisie,
                    est_correcte=correcte,
                )
            )
            corrections.append(
                {
                    "question_id": question.id,
                    "option_choisie_id": option_choisie.id if option_choisie else None,
                    "correcte": correcte,
                    "bonne_option_id": bonne_option.id if bonne_option else None,
                    "bonne_option_texte": bonne_option.texte if bonne_option else None,
                    "explication": question.explication,
                }
            )

        nombre_questions = len(reponses_brutes)
        score = round((nombre_correctes / nombre_questions) * 20, 2) if nombre_questions else 0

        resultat = Resultat.objects.create(
            user=request.user,
            quiz=quiz,
            classe=classe or (quiz.classe if quiz else None),
            serie=serie or (quiz.serie if quiz else None),
            matiere=matiere or (quiz.matiere if quiz else None),
            score=score,
            nombre_questions=nombre_questions,
            nombre_correctes=nombre_correctes,
            termine=True,
        )
        for r in reponses_a_creer:
            r.resultat = resultat
        ReponseUtilisateur.objects.bulk_create(reponses_a_creer)

        return Response(
            {
                "resultat_id": resultat.id,
                "score": float(score),
                "nombre_questions": nombre_questions,
                "nombre_correctes": nombre_correctes,
                "corrections": corrections,
            }
        )

    def get(self, request):
        resultats = (
            Resultat.objects.filter(user=request.user)
            .select_related("quiz", "matiere", "serie", "classe")
            .order_by("-date_passage")
        )

        def label(r):
            if r.quiz:
                return r.quiz.titre
            if r.matiere:
                return f"{r.matiere.nom} ({r.serie.code if r.serie else ''} — {r.classe.nom if r.classe else ''})"
            return "Session de révision"

        return Response(
            [
                {
                    "id": r.id,
                    "label": label(r),
                    "score": float(r.score),
                    "nombre_questions": r.nombre_questions,
                    "nombre_correctes": r.nombre_correctes,
                    "date_passage": r.date_passage,
                }
                for r in resultats
            ]
        )