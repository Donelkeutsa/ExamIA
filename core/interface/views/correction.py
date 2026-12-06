from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.domain.exceptions import DonneesInvalides, ErreurServiceIA, QuotaDepasse
from core.infrastructure.gemini import FournisseurGemini
from core.services.correction import corriger_reponse, lister_corrections


def _label_sujet(s):
    if not s.sujet:
        return None
    return (
        f"{s.sujet.matiere.nom} — {s.sujet.get_session_display()} "
        f"{s.sujet.annee} ({s.sujet.serie.code})"
    )


class CorrigerReponseView(APIView):
    """
    GET  /api/corrections/ : historique des corrections de l'élève.
    POST /api/corrections/ (multipart) : sujet (id, facultatif),
         texte_reponse et/ou image (photo de la copie).
    """

    parser_classes = [MultiPartParser, FormParser, JSONParser]
    permission_classes = [IsAuthenticated]
    fournisseur_ia = FournisseurGemini()

    def get(self, request):
        return Response(
            [
                {
                    "id": s.id,
                    "sujet_id": s.sujet_id,
                    "sujet_label": _label_sujet(s),
                    "texte_reponse": s.texte_reponse,
                    "a_une_image": bool(s.image),
                    "correction_ia": s.correction_ia,
                    "statut": s.statut,
                    "date_creation": s.date_creation,
                }
                for s in lister_corrections(request.user)
            ]
        )

    def post(self, request):
        try:
            resultat = corriger_reponse(
                user=request.user,
                fournisseur=self.fournisseur_ia,
                texte_reponse=request.data.get("texte_reponse") or None,
                image=request.FILES.get("image"),
                sujet_id=request.data.get("sujet"),
            )
        except DonneesInvalides as exc:
            return Response({"erreur": str(exc)}, status=400)
        except QuotaDepasse as exc:
            return Response(
                {
                    "erreur": str(exc),
                    "quota": {"utilises": exc.etat.utilises, "limite": exc.etat.limite},
                },
                status=429,
            )
        except ErreurServiceIA as exc:
            return Response({"erreur": str(exc)}, status=503)

        q = resultat.quota
        return Response(
            {
                "id": resultat.soumission_id,
                "correction": resultat.correction,
                "quota": {"utilises": q.utilises, "limite": q.limite, "restant": q.restant},
            }
        )
