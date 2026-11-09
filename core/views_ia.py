from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import InteractionIA, Question, ReponseOption
from .services_ia import (
    ErreurServiceIA,
    construire_prompt_explication,
    generer_explication,
)


class ExpliquerQuestionView(APIView):
    """
    POST /api/questions/<id>/expliquer/
    Corps optionnel : {"option_choisie_id": <id>}

    Renvoie une explication pédagogique de la question. Si une
    explication a déjà été générée précédemment (stockée sur
    Question.explication), elle est renvoyée directement SANS
    rappeler l'IA — c'est le mécanisme principal de maîtrise des
    coûts : chaque question n'est expliquée par l'IA qu'une seule
    fois au total, jamais une fois par élève.
    """

    def post(self, request, pk):
        question = get_object_or_404(Question, pk=pk)

        # 1. Explication déjà en cache ? On la renvoie directement.
        if question.explication:
            return Response(
                {"explication": question.explication, "depuis_cache": True}
            )

        # 2. Sinon, on génère via l'IA.
        option_choisie_id = request.data.get("option_choisie_id")
        option_choisie_texte = None
        if option_choisie_id:
            option = ReponseOption.objects.filter(
                id=option_choisie_id, question=question
            ).first()
            if option:
                option_choisie_texte = option.texte

        prompt = construire_prompt_explication(question, option_choisie_texte)

        try:
            explication = generer_explication(prompt)
        except ErreurServiceIA as exc:
            return Response(
                {"erreur": str(exc)},
                status=503,
            )

        # 3. On sauvegarde pour toutes les prochaines demandes sur
        # cette question (cache permanent) + on trace l'appel.
        question.explication = explication
        question.save(update_fields=["explication"])

        InteractionIA.objects.create(
            question=question,
            prompt=prompt,
            reponse=explication,
        )

        return Response({"explication": explication, "depuis_cache": False})