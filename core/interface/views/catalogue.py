from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets

from core.interface.serializers import (
    ClasseSerializer,
    MatiereSerializer,
    QuizDetailSerializer,
    QuizListSerializer,
    SerieClasseMatiereSerializer,
    SerieSerializer,
    SujetSerializer,
)
from core.models import Classe, Matiere, Quiz, Serie, SerieClasseMatiere, Sujet


class ClasseViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Classe.objects.all()
    serializer_class = ClasseSerializer


class SerieViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Serie.objects.all()
    serializer_class = SerieSerializer


class MatiereViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Matiere.objects.all()
    serializer_class = MatiereSerializer


class SerieClasseMatiereViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Le "programme" par série/classe. Exemple d'appel côté Flutter :
    GET /api/programme/?serie=2&classe=1
    -> renvoie toutes les matières (+ coefficients) de Terminale C.
    """
    queryset = SerieClasseMatiere.objects.select_related("serie", "classe", "matiere").all()
    serializer_class = SerieClasseMatiereSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["serie", "classe", "matiere"]


class SujetViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Exemple : GET /api/sujets/?classe=2&serie=3&matiere=5&session=BAC
    """
    queryset = Sujet.objects.select_related("serie", "classe", "matiere").all()
    serializer_class = SujetSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["classe", "serie", "matiere", "session", "annee", "corrige_verifie"]


class QuizViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Liste légère par défaut ; /api/quiz/<id>/ renvoie le détail complet
    avec questions + options imbriquées (nécessaire pour jouer le quiz).
    Exemple de filtre : GET /api/quiz/?matiere=5&serie=3&classe=2&type=THEMATIQUE
    """
    queryset = Quiz.objects.select_related("serie", "classe", "matiere", "sujet").all()
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["matiere", "serie", "classe", "type", "sujet"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return QuizDetailSerializer
        return QuizListSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "retrieve":
            qs = qs.prefetch_related("questions__options")
        return qs
