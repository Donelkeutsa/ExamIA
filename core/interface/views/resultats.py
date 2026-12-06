from dataclasses import asdict

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.domain.exceptions import DonneesInvalides, RessourceIntrouvable
from core.services.resultats import lister_resultats, soumettre_resultat


def _label(r):
    if r.quiz:
        return r.quiz.titre
    if r.matiere:
        return f"{r.matiere.nom} ({r.serie.code if r.serie else ''} — {r.classe.nom if r.classe else ''})"
    return "Session de révision"


class SoumettreResultatView(APIView):
    """
    POST /api/resultats/ : {"quiz_id"} OU {"classe_id", "serie_id", "matiere_id"},
                           + "reponses": [{"question_id", "option_id"}, ...]
    GET  /api/resultats/ : historique de l'élève.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        d = request.data
        try:
            r = soumettre_resultat(
                user=request.user,
                reponses=d.get("reponses"),
                quiz_id=d.get("quiz_id"),
                classe_id=d.get("classe_id"),
                serie_id=d.get("serie_id"),
                matiere_id=d.get("matiere_id"),
            )
        except RessourceIntrouvable as exc:
            return Response({"erreur": str(exc)}, status=404)
        except DonneesInvalides as exc:
            return Response({"erreur": str(exc)}, status=400)

        return Response(
            {
                "resultat_id": r.resultat_id,
                "score": r.score,
                "nombre_questions": r.nombre_questions,
                "nombre_correctes": r.nombre_correctes,
                "corrections": [asdict(c) for c in r.corrections],
            }
        )

    def get(self, request):
        return Response(
            [
                {
                    "id": r.id,
                    "label": _label(r),
                    "score": float(r.score),
                    "nombre_questions": r.nombre_questions,
                    "nombre_correctes": r.nombre_correctes,
                    "date_passage": r.date_passage,
                }
                for r in lister_resultats(request.user)
            ]
        )
