from django.contrib import admin

from .models import (
    Classe,
    InteractionIA,
    Matiere,
    MessageChat,
    ProfilScolaire,
    Question,
    Quiz,
    ReponseOption,
    ReponseUtilisateur,
    Resultat,
    Serie,
    SerieClasseMatiere,
    SoumissionCorrection,
    Sujet,
)


@admin.register(Classe)
class ClasseAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")


@admin.register(Serie)
class SerieAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")


@admin.register(Matiere)
class MatiereAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "a_composante_ecrite")
    list_filter = ("a_composante_ecrite",)


@admin.register(SerieClasseMatiere)
class SerieClasseMatiereAdmin(admin.ModelAdmin):
    list_display = ("serie", "classe", "matiere", "coefficient")
    list_filter = ("serie", "classe")


@admin.register(ProfilScolaire)
class ProfilScolaireAdmin(admin.ModelAdmin):
    list_display = ("user", "classe", "serie", "date_creation")
    list_filter = ("classe", "serie")


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    list_display = ("matiere", "serie", "classe", "session", "annee", "corrige_verifie")
    list_filter = ("serie", "classe", "session", "annee", "corrige_verifie")
    search_fields = ("matiere__nom",)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("titre", "type", "matiere", "serie", "classe", "sujet")
    list_filter = ("type", "serie", "classe", "matiere")
    inlines = [QuestionInline]


class ReponseOptionInline(admin.TabularInline):
    model = ReponseOption
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("__str__", "quiz", "ordre")
    list_filter = ("quiz",)
    inlines = [ReponseOptionInline]


@admin.register(Resultat)
class ResultatAdmin(admin.ModelAdmin):
    list_display = (
        "device_id", "quiz", "matiere", "serie", "classe",
        "score", "nombre_correctes", "nombre_questions", "date_passage",
    )
    list_filter = ("termine", "date_passage", "matiere", "serie", "classe")
    search_fields = ("device_id",)


@admin.register(ReponseUtilisateur)
class ReponseUtilisateurAdmin(admin.ModelAdmin):
    list_display = ("resultat", "question", "option_choisie", "est_correcte")


@admin.register(InteractionIA)
class InteractionIAAdmin(admin.ModelAdmin):
    list_display = ("type_interaction", "user", "device_id", "question", "date_creation", "cout_estime")
    list_filter = ("type_interaction", "date_creation")
    search_fields = ("device_id",)


@admin.register(SoumissionCorrection)
class SoumissionCorrectionAdmin(admin.ModelAdmin):
    list_display = ("device_id", "sujet", "statut", "date_creation")
    list_filter = ("statut", "date_creation")
    search_fields = ("device_id",)


@admin.register(MessageChat)
class MessageChatAdmin(admin.ModelAdmin):
    list_display = ("device_id", "role", "sujet", "question", "date_creation")
    list_filter = ("role", "date_creation")
    search_fields = ("device_id", "contenu")
