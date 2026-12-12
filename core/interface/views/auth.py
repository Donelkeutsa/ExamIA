from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.domain.exceptions import (
    DonneesInvalides,
    EmailNonConfirme,
    ErreurEnvoiEmail,
    IdentifiantsInvalides,
    LienExpire,
    LienInvalide,
    RessourceIntrouvable,
)
from core.infrastructure.email import EnvoyeurEmailDjango
from core.services.auth import confirmer_email, connecter, deconnecter, inscrire


class InscriptionView(APIView):
    """POST /api/auth/inscription/ : {"email", "password"} → compte désactivé + e-mail."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "inscription"
    envoyeur_email = EnvoyeurEmailDjango()

    def post(self, request):
        try:
            email = inscrire(
                email=request.data.get("email"),
                mot_de_passe=request.data.get("password") or "",
                envoyeur=self.envoyeur_email,
                construire_lien=lambda code: request.build_absolute_uri(
                    f"/api/auth/verifier-email/{code}/"
                ),
            )
        except DonneesInvalides as exc:
            return Response({"erreur": str(exc)}, status=400)
        except ErreurEnvoiEmail as exc:
            return Response({"erreur": str(exc)}, status=503)

        return Response(
            {
                "detail": (
                    "Compte créé. Vérifie ta boîte mail (et tes spams) pour "
                    "confirmer ton adresse avant de te connecter."
                ),
                "email": email,
            },
            status=201,
        )


class VerifierEmailView(APIView):
    """GET /api/auth/verifier-email/<code>/ : lien cliqué depuis l'e-mail (page HTML)."""

    def get(self, request, token):
        try:
            confirmer_email(token)
        except LienExpire:
            return HttpResponse(
                "<h2>Lien expiré</h2><p>Ce lien de confirmation a expiré "
                "(48h). Réinscris-toi pour en recevoir un nouveau.</p>",
                status=400,
            )
        except LienInvalide:
            return HttpResponse("<h2>Lien invalide</h2>", status=400)
        except RessourceIntrouvable:
            return HttpResponse("<h2>Compte introuvable</h2>", status=404)

        return HttpResponse(
            "<h2>Compte confirmé ✅</h2>"
            "<p>Tu peux maintenant retourner sur l'application ExamIA "
            "et te connecter.</p>"
        )


class ConnexionView(APIView):
    """POST /api/auth/connexion/ : {"email", "password"} → {"token", "email"}."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "connexion"

    def post(self, request):
        try:
            jeton, email = connecter(
                request.data.get("email"), request.data.get("password") or ""
            )
        except DonneesInvalides as exc:
            return Response({"erreur": str(exc)}, status=400)
        except EmailNonConfirme as exc:
            return Response({"erreur": str(exc)}, status=403)
        except IdentifiantsInvalides as exc:
            return Response({"erreur": str(exc)}, status=401)
        return Response({"token": jeton, "email": email})


class ProfilView(APIView):
    """GET /api/auth/profil/ : vérifie que le jeton stocké dans l'appli est valide."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"email": request.user.email})


class DeconnexionView(APIView):
    """POST /api/auth/deconnexion/ : invalide réellement le jeton côté serveur."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        deconnecter(request.user)
        return Response({"detail": "Déconnecté."})
