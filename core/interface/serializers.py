from rest_framework import serializers

from core.models import (
    Classe,
    Matiere,
    Question,
    Quiz,
    ReponseOption,
    Serie,
    SerieClasseMatiere,
    Sujet,
)


class ClasseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classe
        fields = ["id", "code", "nom"]


class SerieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Serie
        fields = ["id", "code", "nom"]


class MatiereSerializer(serializers.ModelSerializer):
    class Meta:
        model = Matiere
        fields = ["id", "code", "nom", "a_composante_ecrite"]


class SerieClasseMatiereSerializer(serializers.ModelSerializer):
    """
    Représente le "programme" d'une série/classe : quelles matières,
    avec quel coefficient. C'est cet endpoint que Flutter appelle pour
    construire la liste de matières à réviser pour le profil de l'élève.
    """
    matiere = MatiereSerializer(read_only=True)
    serie = SerieSerializer(read_only=True)
    classe = ClasseSerializer(read_only=True)

    class Meta:
        model = SerieClasseMatiere
        fields = ["id", "serie", "classe", "matiere", "coefficient"]


class SujetSerializer(serializers.ModelSerializer):
    matiere = MatiereSerializer(read_only=True)
    serie = SerieSerializer(read_only=True)
    classe = ClasseSerializer(read_only=True)

    class Meta:
        model = Sujet
        fields = [
            "id", "classe", "serie", "matiere", "session", "annee",
            "fichier_sujet", "corrige_verifie",
        ]


class ReponseOptionSerializer(serializers.ModelSerializer):
    """
    Version PUBLIQUE utilisée quand l'élève consulte/joue un quiz.
    Ne révèle volontairement PAS `est_correcte` : sinon la bonne réponse
    serait visible dans le JSON brut avant même que l'élève réponde.
    """
    class Meta:
        model = ReponseOption
        fields = ["id", "texte", "ordre"]


class ReponseOptionCorrectionSerializer(serializers.ModelSerializer):
    """
    Version COMPLÈTE (avec est_correcte), à n'utiliser que côté
    correction — typiquement après que l'élève a soumis ses réponses
    à l'endpoint de résultats (à construire à l'étape suivante).
    Ne PAS brancher cette version sur une vue accessible avant d'avoir
    l'endpoint de soumission, sinon on recrée la même fuite.
    """
    class Meta:
        model = ReponseOption
        fields = ["id", "texte", "est_correcte", "ordre"]


class QuestionSerializer(serializers.ModelSerializer):
    options = ReponseOptionSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ["id", "enonce", "explication", "ordre", "options"]


class QuizListSerializer(serializers.ModelSerializer):
    """Version légère pour la liste des quiz (pas de questions imbriquées)."""
    matiere = MatiereSerializer(read_only=True)
    serie = SerieSerializer(read_only=True)
    classe = ClasseSerializer(read_only=True)
    nombre_questions = serializers.IntegerField(source="questions.count", read_only=True)

    class Meta:
        model = Quiz
        fields = [
            "id", "titre", "type", "sujet", "matiere", "serie", "classe",
            "nombre_questions", "date_creation",
        ]


class QuizDetailSerializer(serializers.ModelSerializer):
    """Version complète pour jouer un quiz précis : questions + options imbriquées."""
    matiere = MatiereSerializer(read_only=True)
    serie = SerieSerializer(read_only=True)
    classe = ClasseSerializer(read_only=True)
    questions = QuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = [
            "id", "titre", "type", "sujet", "matiere", "serie", "classe",
            "date_creation", "questions",
        ]
