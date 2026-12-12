from rest_framework.response import Response
from rest_framework.views import APIView

from core.domain.exceptions import ErreurServiceIA, RessourceIntrouvable
from core.infrastructure.gemini import FournisseurGemini
from core.services.explication import expliquer_question


class ExpliquerQuestionView(APIView):
    """
    POST /api/questions/<id>/expliquer/
    Corps optionnel : {"option_choisie_id": <id>}
    """

    fournisseur_ia = FournisseurGemini()

    def post(self, request, pk):
        try:
            resultat = expliquer_question(
                question_id=pk,
                fournisseur=self.fournisseur_ia,
                option_choisie_id=request.data.get("option_choisie_id"),
            )
        except RessourceIntrouvable as exc:
            return Response({"erreur": str(exc)}, status=404)
        except ErreurServiceIA as exc:
            return Response({"erreur": str(exc)}, status=503)

        return Response(
            {"explication": resultat.explication, "depuis_cache": resultat.depuis_cache}
        )
