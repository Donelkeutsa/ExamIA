from dataclasses import asdict

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.domain.exceptions import DonneesInvalides, ErreurServiceIA, QuotaDepasse
from core.infrastructure.gemini import FournisseurGemini
from core.services.chat import envoyer_message, historique_conversation, lister_conversations
from core.services.quota import etat_quota


class ChatIAView(APIView):
    """
    GET  /api/chat/?sujet=<id>&question=<id> : historique du fil.
    POST /api/chat/ : {"message", "sujet"?, "question"?}
    """

    permission_classes = [IsAuthenticated]
    fournisseur_ia = FournisseurGemini()

    def get(self, request):
        messages = historique_conversation(
            user=request.user,
            fournisseur=self.fournisseur_ia,
            sujet_id=request.query_params.get("sujet"),
            question_id=request.query_params.get("question"),
        )
        return Response(
            [
                {"id": m.id, "role": m.role, "contenu": m.contenu, "date_creation": m.date_creation}
                for m in messages
            ]
        )

    def post(self, request):
        try:
            r = envoyer_message(
                user=request.user,
                fournisseur=self.fournisseur_ia,
                message=request.data.get("message"),
                sujet_id=request.data.get("sujet"),
                question_id=request.data.get("question"),
            )
        except DonneesInvalides as exc:
            return Response({"erreur": str(exc)}, status=400)
        except QuotaDepasse as exc:
            return Response(
                {"erreur": str(exc), "quota": {"utilises": exc.etat.utilises, "limite": exc.etat.limite}},
                status=429,
            )
        except ErreurServiceIA as exc:
            return Response({"erreur": str(exc)}, status=503)

        q = r.quota
        return Response(
            {"reponse": r.reponse, "quota": {"utilises": q.utilises, "limite": q.limite, "restant": q.restant}}
        )


class QuotaIAView(APIView):
    """GET /api/quota/ : quota du compte connecté, sans le consommer."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = etat_quota(request.user)
        return Response(
            {"utilises": q.utilises, "limite": q.limite, "restant": q.restant, "autorise": q.autorise}
        )


class ConversationsIAView(APIView):
    """GET /api/chat/conversations/ : les fils de discussion de l'élève."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([asdict(c) for c in lister_conversations(request.user)])
