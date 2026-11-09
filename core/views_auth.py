from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.core.validators import validate_email
from django.http import HttpResponse
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

# Durée de validité du lien de confirmation reçu par email.
DUREE_VALIDITE_LIEN_SECONDES = 48 * 3600  # 48 heures
SEL_SIGNATURE = "verification-email-examia"


def _generer_token_verification(user_id):
    return TimestampSigner(salt=SEL_SIGNATURE).sign(str(user_id))


def _lire_token_verification(token):
    """Renvoie l'id utilisateur si le token est valide, sinon lève
    BadSignature (falsifié) ou SignatureExpired (lien trop vieux)."""
    valeur = TimestampSigner(salt=SEL_SIGNATURE).unsign(
        token, max_age=DUREE_VALIDITE_LIEN_SECONDES
    )
    return int(valeur)


class InscriptionView(APIView):
    """
    POST /api/auth/inscription/
    Corps JSON : {"email": "...", "password": "..."}

    Crée le compte élève (email + mot de passe) MAIS désactivé
    (is_active=False) tant que l'adresse n'est pas confirmée — un
    email de validation est envoyé, et AUCUN jeton n'est délivré à ce
    stade. L'élève doit cliquer le lien reçu avant de pouvoir se
    connecter.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "inscription"

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""

        if not email or not password:
            return Response(
                {"erreur": "email et password sont obligatoires."}, status=400
            )

        try:
            validate_email(email)
        except ValidationError:
            return Response({"erreur": "Adresse email invalide."}, status=400)

        if len(password) < 6:
            return Response(
                {"erreur": "Le mot de passe doit faire au moins 6 caractères."},
                status=400,
            )

        if User.objects.filter(username=email).exists():
            return Response(
                {"erreur": "Un compte existe déjà avec cet email."}, status=400
            )

        user = User.objects.create_user(
            username=email, email=email, password=password, is_active=False
        )

        token_verif = _generer_token_verification(user.id)
        lien = request.build_absolute_uri(
            f"/api/auth/verifier-email/{token_verif}/"
        )

        try:
            send_mail(
                subject="Confirme ton compte ExamIA",
                message=(
                    "Bienvenue sur ExamIA !\n\n"
                    "Clique sur ce lien pour confirmer ton adresse email "
                    f"et activer ton compte :\n{lien}\n\n"
                    "Ce lien expire dans 48 heures."
                ),
                from_email=None,  # utilise DEFAULT_FROM_EMAIL
                recipient_list=[email],
            )
        except Exception as exc:  # noqa: BLE001
            # On supprime le compte plutôt que de laisser un élève
            # bloqué avec un compte qu'il ne pourra jamais valider.
            user.delete()
            return Response(
                {"erreur": f"Échec de l'envoi de l'email de confirmation : {exc}"},
                status=503,
            )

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
    """
    GET /api/auth/verifier-email/<token>/
    Lien cliqué depuis l'email reçu — active le compte. Renvoie une
    page HTML simple (ouverte depuis un navigateur/client mail, pas
    depuis l'app), pas du JSON.
    """

    def get(self, request, token):
        try:
            user_id = _lire_token_verification(token)
        except SignatureExpired:
            return HttpResponse(
                "<h2>Lien expiré</h2><p>Ce lien de confirmation a expiré "
                "(48h). Réinscris-toi pour en recevoir un nouveau.</p>",
                status=400,
            )
        except BadSignature:
            return HttpResponse(
                "<h2>Lien invalide</h2>", status=400
            )

        user = User.objects.filter(id=user_id).first()
        if not user:
            return HttpResponse("<h2>Compte introuvable</h2>", status=404)

        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])

        return HttpResponse(
            "<h2>Compte confirmé ✅</h2>"
            "<p>Tu peux maintenant retourner sur l'application ExamIA "
            "et te connecter.</p>"
        )


class ConnexionView(APIView):
    """
    POST /api/auth/connexion/
    Corps JSON : {"email": "...", "password": "..."}
    Fonctionne depuis n'importe quel appareil — l'identité est le
    compte (email/mot de passe), plus un identifiant d'appareil.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "connexion"

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""

        if not email or not password:
            return Response(
                {"erreur": "email et password sont obligatoires."}, status=400
            )

        user = authenticate(username=email, password=password)
        if not user:
            # authenticate() renvoie None aussi bien pour un mauvais
            # mot de passe que pour un compte désactivé (is_active
            # =False) — on distingue les deux cas nous-mêmes pour un
            # message plus utile à l'élève.
            compte = User.objects.filter(username=email).first()
            if compte and not compte.is_active and compte.check_password(password):
                return Response(
                    {
                        "erreur": (
                            "Confirme d'abord ton adresse email — vérifie "
                            "ta boîte mail (et tes spams)."
                        )
                    },
                    status=403,
                )
            return Response(
                {"erreur": "Email ou mot de passe incorrect."}, status=401
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "email": user.email})


class ProfilView(APIView):
    """
    GET /api/auth/profil/
    Infos du compte connecté — sert aussi à vérifier côté app que le
    jeton stocké localement est toujours valide (ex : au démarrage).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"email": request.user.email})


class DeconnexionView(APIView):
    """
    POST /api/auth/deconnexion/
    Invalide réellement le jeton côté serveur (contrairement à un
    simple nettoyage local) — un jeton supprimé ici ne peut plus être
    réutilisé, même s'il a été intercepté ou copié ailleurs.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.user.auth_token.delete()
        return Response({"detail": "Déconnecté."})