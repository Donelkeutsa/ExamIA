from rest_framework.response import Response
from rest_framework.views import APIView

from core.interface.serializers import QuestionSerializer
from core.models import Question


class QuizPoolView(APIView):
    """
    GET /api/quiz/pool/?classe=<id>&serie=<id>&matiere=<id>

    Renvoie TOUTES les questions de TOUS les quiz correspondant à
    cette combinaison classe/série/matière, mélangées et
    indépendantes de l'année d'origine du sujet — remplace la logique
    "un quiz = un ancien sujet précis" par une session de révision
    unique par matière, qui pioche dans l'ensemble des questions
    disponibles pour cette matière.
    """

    def get(self, request):
        classe_id = request.query_params.get("classe")
        serie_id = request.query_params.get("serie")
        matiere_id = request.query_params.get("matiere")

        if not all([classe_id, serie_id, matiere_id]):
            return Response(
                {"erreur": "classe, serie et matiere sont obligatoires."},
                status=400,
            )

        questions = (
            Question.objects.filter(
                quiz__classe_id=classe_id,
                quiz__serie_id=serie_id,
                quiz__matiere_id=matiere_id,
            )
            .select_related("quiz")
            .prefetch_related("options")
            .order_by("?")  # mélange côté base — indépendant de l'année/du quiz d'origine
        )

        serializer = QuestionSerializer(
            questions, many=True, context={"request": request}
        )
        return Response(
            {
                "nombre_questions": questions.count(),
                "questions": serializer.data,
            }
        )
