from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ClasseViewSet,
    MatiereViewSet,
    QuizViewSet,
    SerieClasseMatiereViewSet,
    SerieViewSet,
    SujetViewSet,
)
from .interface.views.explication import ExpliquerQuestionView
from .interface.views.correction import CorrigerReponseView
from .interface.views.chat import ChatIAView, ConversationsIAView, QuotaIAView
from .interface.views.auth import (
    ConnexionView,
    DeconnexionView,
    InscriptionView,
    ProfilView,
    VerifierEmailView,
)
from .views_quiz_pool import QuizPoolView
from .interface.views.resultats import SoumettreResultatView

router = DefaultRouter()
router.register("classes", ClasseViewSet, basename="classe")
router.register("series", SerieViewSet, basename="serie")
router.register("matieres", MatiereViewSet, basename="matiere")
router.register("programme", SerieClasseMatiereViewSet, basename="programme")
router.register("sujets", SujetViewSet, basename="sujet")
router.register("quiz", QuizViewSet, basename="quiz")

urlpatterns = [
    # IMPORTANT : ce path doit rester AVANT router.urls, sinon le
    # routeur DRF pour quiz/<pk>/ intercepte "quiz/pool/" en croyant
    # que "pool" est un identifiant de quiz (404 garanti).
    path("quiz/pool/", QuizPoolView.as_view(), name="quiz-pool"),
] + router.urls + [
    path(
        "questions/<int:pk>/expliquer/",
        ExpliquerQuestionView.as_view(),
        name="expliquer-question",
    ),
    path("corrections/", CorrigerReponseView.as_view(), name="corriger-reponse"),
    path("chat/", ChatIAView.as_view(), name="chat-ia"),
    path(
        "chat/conversations/",
        ConversationsIAView.as_view(),
        name="conversations-ia",
    ),
    path("quota/", QuotaIAView.as_view(), name="quota-ia"),
    path("resultats/", SoumettreResultatView.as_view(), name="soumettre-resultat"),
    path("auth/inscription/", InscriptionView.as_view(), name="inscription"),
    path(
        "auth/verifier-email/<str:token>/",
        VerifierEmailView.as_view(),
        name="verifier-email",
    ),
    path("auth/connexion/", ConnexionView.as_view(), name="connexion"),
    path("auth/profil/", ProfilView.as_view(), name="profil"),
    path("auth/deconnexion/", DeconnexionView.as_view(), name="deconnexion"),
]