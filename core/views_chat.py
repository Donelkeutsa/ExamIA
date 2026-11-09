from django.db.models import Count, Max
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import InteractionIA, MessageChat, Question, Sujet
from .services_ia import (
    ErreurServiceIA,
    construire_prompt_chat,
    extraire_contenu_sujet,
    generer_reponse_chat,
    quota_restant,
)

NB_MESSAGES_HISTORIQUE = 10  # nombre de messages passés inclus comme contexte


class ChatIAView(APIView):
    """
    GET  /api/chat/?sujet=<id>&question=<id> — nécessite un compte.
         Historique des messages pour ce contexte. Si ni sujet ni
         question ne sont fournis, c'est le fil "libre" du compte.

    POST /api/chat/
         Corps JSON : {"message", "sujet"?, "question"?}
         Envoie un message et renvoie la réponse de l'IA.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        sujet_id = request.query_params.get("sujet")
        question_id = request.query_params.get("question")

        messages = list(
            MessageChat.objects.filter(
                user=request.user,
                sujet_id=sujet_id or None,
                question_id=question_id or None,
            )
        )

        # Première ouverture d'une conversation liée à un sujet : on
        # injecte le contenu du sujet comme premier message, pour que
        # l'élève puisse le lire et y répondre sans quitter le fil.
        # Le texte lui-même est mis en cache sur le Sujet (un seul
        # appel IA pour tous les élèves, jamais par élève).
        if sujet_id and not messages:
            sujet = Sujet.objects.filter(id=sujet_id).first()
            if sujet and sujet.fichier_sujet:
                if not sujet.contenu_extrait:
                    try:
                        sujet.fichier_sujet.open("rb")
                        pdf_bytes = sujet.fichier_sujet.read()
                    finally:
                        sujet.fichier_sujet.close()
                    try:
                        sujet.contenu_extrait = extraire_contenu_sujet(pdf_bytes)
                        sujet.save(update_fields=["contenu_extrait"])
                    except ErreurServiceIA:
                        sujet = None  # on n'injecte rien si l'extraction échoue

                if sujet and sujet.contenu_extrait:
                    message_sujet = MessageChat.objects.create(
                        user=request.user,
                        sujet_id=sujet_id,
                        question_id=question_id or None,
                        role=MessageChat.Role.IA,
                        contenu=f"📄 SUJET À TRAITER :\n\n{sujet.contenu_extrait}",
                    )
                    messages = [message_sujet]

        return Response(
            [
                {
                    "id": m.id,
                    "role": m.role,
                    "contenu": m.contenu,
                    "date_creation": m.date_creation,
                }
                for m in messages
            ]
        )

    def post(self, request):
        message = request.data.get("message")
        if not message:
            return Response({"erreur": "message est obligatoire."}, status=400)

        autorise, utilises, limite = quota_restant(request.user)
        if not autorise:
            return Response(
                {
                    "erreur": f"Quota quotidien atteint ({utilises}/{limite}). Réessaie demain.",
                    "quota": {"utilises": utilises, "limite": limite},
                },
                status=429,
            )

        sujet = None
        sujet_id = request.data.get("sujet")
        if sujet_id:
            sujet = Sujet.objects.filter(id=sujet_id).first()

        question = None
        question_id = request.data.get("question")
        if question_id:
            question = Question.objects.filter(id=question_id).first()

        historique = list(
            MessageChat.objects.filter(
                user=request.user, sujet=sujet, question=question
            ).order_by("-date_creation")[:NB_MESSAGES_HISTORIQUE]
        )[::-1]

        prompt = construire_prompt_chat(
            message, historique=historique, sujet=sujet, question=question
        )

        sujet_pdf_bytes = None
        if sujet and sujet.fichier_sujet:
            try:
                sujet.fichier_sujet.open("rb")
                sujet_pdf_bytes = sujet.fichier_sujet.read()
            finally:
                sujet.fichier_sujet.close()

        try:
            reponse_ia = generer_reponse_chat(prompt, sujet_pdf_bytes=sujet_pdf_bytes)
        except ErreurServiceIA as exc:
            return Response({"erreur": str(exc)}, status=503)

        MessageChat.objects.create(
            user=request.user,
            sujet=sujet,
            question=question,
            role=MessageChat.Role.ELEVE,
            contenu=message,
        )
        MessageChat.objects.create(
            user=request.user,
            sujet=sujet,
            question=question,
            role=MessageChat.Role.IA,
            contenu=reponse_ia,
        )

        InteractionIA.objects.create(
            user=request.user,
            type_interaction=InteractionIA.TypeInteraction.QUESTION_LIBRE,
            question=question,
            prompt=prompt,
            reponse=reponse_ia,
        )

        _, utilises_apres, limite = quota_restant(request.user)
        return Response(
            {
                "reponse": reponse_ia,
                "quota": {
                    "utilises": utilises_apres,
                    "limite": limite,
                    "restant": limite - utilises_apres,
                },
            }
        )


class QuotaIAView(APIView):
    """GET /api/quota/ — consulter le quota du compte connecté sans le consommer."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        autorise, utilises, limite = quota_restant(request.user)
        return Response(
            {
                "utilises": utilises,
                "limite": limite,
                "restant": limite - utilises,
                "autorise": autorise,
            }
        )


class ConversationsIAView(APIView):
    """
    GET /api/chat/conversations/
    Liste les fils de discussion distincts du compte connecté (un fil
    par combinaison sujet+question, plus le fil "libre" sans
    contexte), triés du plus récent au plus ancien — alimente le
    tiroir latéral de l'écran IA.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        groupes = (
            MessageChat.objects.filter(user=request.user)
            .values("sujet_id", "question_id")
            .annotate(
                dernier_message_date=Max("date_creation"),
                nombre_messages=Count("id"),
            )
            .order_by("-dernier_message_date")
        )

        conversations = []
        for g in groupes:
            sujet = None
            question = None
            if g["sujet_id"]:
                sujet = (
                    Sujet.objects.select_related("matiere", "serie")
                    .filter(id=g["sujet_id"])
                    .first()
                )
            if g["question_id"]:
                question = Question.objects.filter(id=g["question_id"]).first()

            if sujet:
                label = (
                    f"{sujet.matiere.nom} — {sujet.get_session_display()} "
                    f"{sujet.annee} ({sujet.serie.code})"
                )
            elif question:
                label = question.enonce[:60]
            else:
                label = "Discussion libre"

            dernier = (
                MessageChat.objects.filter(
                    user=request.user,
                    sujet_id=g["sujet_id"],
                    question_id=g["question_id"],
                )
                .order_by("-date_creation")
                .first()
            )

            conversations.append(
                {
                    "sujet_id": g["sujet_id"],
                    "question_id": g["question_id"],
                    "label": label,
                    "dernier_message": dernier.contenu[:80] if dernier else "",
                    "date_dernier_message": g["dernier_message_date"],
                    "nombre_messages": g["nombre_messages"],
                }
            )

        return Response(conversations)