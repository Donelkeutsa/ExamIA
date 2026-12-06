from django.conf import settings
from django.db import models

# ------------------------------------------------------------
# 1. RÉFÉRENTIELS DE BASE
# ------------------------------------------------------------

class Classe(models.Model):
    code = models.CharField(max_length=20, unique=True)   # 'PREMIERE', 'TERMINALE'
    nom = models.CharField(max_length=50)

    def __str__(self):
        return self.nom


class Serie(models.Model):
    code = models.CharField(max_length=10, unique=True)   # 'A4', 'C', 'D', 'TI'
    nom = models.CharField(max_length=100)

    def __str__(self):
        return self.code


class Matiere(models.Model):
    code = models.CharField(max_length=30, unique=True)   # 'MATHS', 'PHYSIQUE_CHIMIE', ...
    nom = models.CharField(max_length=100)
    a_composante_ecrite = models.BooleanField(default=True)

    def __str__(self):
        return self.nom


class SerieClasseMatiere(models.Model):
    """
    Table pivot : encode quelle matière existe pour quelle série,
    à quelle classe, avec quel coefficient.
    C'est ici que vivent les règles comme "Français seulement en
    Première" ou "Philo seulement en Terminale" : on ne crée tout
    simplement pas la ligne correspondante si la matière n'existe
    pas pour cette combinaison classe/série.
    """
    serie = models.ForeignKey(Serie, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE)
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE)
    coefficient = models.DecimalField(max_digits=4, decimal_places=1)

    class Meta:
        ordering = ["serie", "classe", "matiere"]
        constraints = [
            models.UniqueConstraint(
                fields=["serie", "classe", "matiere"],
                name="uniq_serie_classe_matiere",
            )
        ]

    def __str__(self):
        return f"{self.serie.code} / {self.classe.code} / {self.matiere.code} (coef {self.coefficient})"


# ------------------------------------------------------------
# 2. UTILISATEURS
# ------------------------------------------------------------

class ProfilScolaire(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} — {self.serie.code} {self.classe.code}"


# ------------------------------------------------------------
# 3. ANCIENS SUJETS D'EXAMEN
# ------------------------------------------------------------

def sujet_upload_path(instance, filename):
    """
    Organise les fichiers uploadés sur le disque en reproduisant la
    même hiérarchie que la base : sujets/<classe>/<serie>/<matiere>/
    <session>_<annee>/<nom_original_du_fichier>.
    Évite d'avoir des centaines de PDF en vrac dans un seul dossier.
    """
    return (
        f"sujets/{instance.classe.code}/{instance.serie.code}/"
        f"{instance.matiere.code}/{instance.session}_{instance.annee}/{filename}"
    )


class Sujet(models.Model):
    class Session(models.TextChoices):
        PROBATOIRE = "PROBATOIRE", "Probatoire"
        BAC = "BAC", "Baccalauréat"

    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT)
    session = models.CharField(max_length=20, choices=Session.choices)
    annee = models.PositiveIntegerField()
    fichier_sujet = models.FileField(
        upload_to=sujet_upload_path, blank=True, null=True
    )
    # NB : pas de champ fichier pour le corrigé — la correction est prévue
    # comme une fonctionnalité générée par l'IA (voir InteractionIA), pas
    # comme un document à uploader manuellement. Si un besoin d'upload de
    # corrigé officiel apparaît plus tard, ce champ pourra être réintroduit
    # de la même façon que fichier_sujet.
    corrige_verifie = models.BooleanField(default=False)
    date_ajout = models.DateTimeField(auto_now_add=True)
    # Cache du texte du sujet, extrait une seule fois par l'IA (jamais
    # par élève) — évite un appel IA à chaque fois qu'un élève ouvre
    # la conversation liée à ce sujet. Voir ConversationsIAView /
    # ChatIAView pour l'injection dans le fil de discussion.
    contenu_extrait = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["classe", "serie", "matiere", "session", "annee"],
                name="uniq_sujet_classe_serie_matiere_session_annee",
            )
        ]

    def __str__(self):
        return f"{self.matiere.code} — {self.serie.code} {self.classe.code} — {self.session} {self.annee}"


# ------------------------------------------------------------
# 4. QUIZ / QUESTIONS
# ------------------------------------------------------------

class Quiz(models.Model):
    class TypeQuiz(models.TextChoices):
        SUJET = "SUJET", "Basé sur un ancien sujet"
        THEMATIQUE = "THEMATIQUE", "Thématique"

    titre = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=TypeQuiz.choices)
    sujet = models.ForeignKey(Sujet, on_delete=models.SET_NULL, null=True, blank=True)
    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    serie = models.ForeignKey(Serie, on_delete=models.PROTECT)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titre


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    enonce = models.TextField()
    explication = models.TextField(blank=True, null=True)
    ordre = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordre"]

    def __str__(self):
        return self.enonce[:60]


class ReponseOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    texte = models.TextField()
    est_correcte = models.BooleanField(default=False)
    ordre = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordre"]

    def __str__(self):
        return self.texte[:60]


# ------------------------------------------------------------
# 5. RÉSULTATS ÉLÈVE
# ------------------------------------------------------------

class Resultat(models.Model):
    # NB : nullable tant qu'il n'y a pas de vrais comptes élève (comme
    # ailleurs dans le projet) — device_id sert d'identité provisoire.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True
    )
    device_id = models.CharField(max_length=100, blank=True, null=True, db_index=True)

    # quiz reste rempli pour une session sur un quiz précis (mode
    # historique). Nullable pour le mode "lot mélangé" par matière
    # (la session traverse plusieurs Quiz, un par ancien sujet) — dans
    # ce cas, classe/serie/matiere décrivent la session à la place.
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, null=True, blank=True)
    classe = models.ForeignKey(Classe, on_delete=models.SET_NULL, null=True, blank=True)
    serie = models.ForeignKey(Serie, on_delete=models.SET_NULL, null=True, blank=True)
    matiere = models.ForeignKey(Matiere, on_delete=models.SET_NULL, null=True, blank=True)

    score = models.DecimalField(max_digits=5, decimal_places=2)  # note sur 20
    nombre_questions = models.PositiveIntegerField(default=0)
    nombre_correctes = models.PositiveIntegerField(default=0)
    date_passage = models.DateTimeField(auto_now_add=True)
    termine = models.BooleanField(default=True)

    def __str__(self):
        cible = self.quiz.titre if self.quiz else f"{self.matiere} ({self.serie}/{self.classe})"
        return f"{self.user or self.device_id} — {cible} — {self.score}/20"


class ReponseUtilisateur(models.Model):
    resultat = models.ForeignKey(Resultat, on_delete=models.CASCADE, related_name="reponses")
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    option_choisie = models.ForeignKey(
        ReponseOption, on_delete=models.SET_NULL, null=True, blank=True
    )
    est_correcte = models.BooleanField(default=False)


# ------------------------------------------------------------
# 6. IA — SUIVI DES INTERACTIONS (coût + traçabilité)
# ------------------------------------------------------------

class InteractionIA(models.Model):
    class TypeInteraction(models.TextChoices):
        EXPLICATION = "EXPLICATION", "Explication de question"
        CORRECTION = "CORRECTION", "Correction de réponse"
        QUESTION_LIBRE = "QUESTION_LIBRE", "Question libre (chat)"
        GENERATION_QUIZ = "GENERATION_QUIZ", "Génération de quiz (admin)"

    # NB : nullable tant que l'authentification élève n'existe pas encore
    # (voir roadmap). Une fois l'auth en place, on pourra commencer à
    # associer chaque interaction à un vrai utilisateur.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    # Identifiant généré côté téléphone (persisté localement), utilisé
    # comme identité provisoire pour le quota IA tant qu'il n'y a pas
    # de vrais comptes élève. Indexé car interrogé à chaque appel IA
    # (compter les interactions du jour pour cet appareil).
    device_id = models.CharField(max_length=100, blank=True, null=True, db_index=True)
    type_interaction = models.CharField(
        max_length=20,
        choices=TypeInteraction.choices,
        default=TypeInteraction.EXPLICATION,
    )
    question = models.ForeignKey(Question, on_delete=models.SET_NULL, null=True, blank=True)
    prompt = models.TextField()
    reponse = models.TextField(blank=True, null=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    cout_estime = models.DecimalField(max_digits=8, decimal_places=4, blank=True, null=True)

    def __str__(self):
        return f"{self.user or self.device_id} — {self.type_interaction} — {self.date_creation:%Y-%m-%d %H:%M}"


def correction_upload_path(instance, filename):
    """Range les photos de copies par device_id et par jour, pour ne
    pas se retrouver avec des milliers de fichiers en vrac."""
    jour = instance.date_creation.strftime("%Y-%m-%d") if instance.date_creation else "en_attente"
    return f"corrections/{instance.device_id}/{jour}/{filename}"


class SoumissionCorrection(models.Model):
    """
    Une réponse d'élève soumise pour correction par l'IA — soit tapée
    au clavier (texte_reponse), soit photographiée (image, copie
    manuscrite). Les deux champs sont facultatifs individuellement
    mais au moins l'un des deux doit être fourni (vérifié côté vue).
    """
    class Statut(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        TERMINEE = "TERMINEE", "Terminée"
        ERREUR = "ERREUR", "Erreur"

    device_id = models.CharField(max_length=100, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    sujet = models.ForeignKey(Sujet, on_delete=models.SET_NULL, null=True, blank=True)
    texte_reponse = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to=correction_upload_path, blank=True, null=True)
    correction_ia = models.TextField(blank=True, null=True)
    statut = models.CharField(
        max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE
    )
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Correction {self.device_id} — {self.sujet or 'sans sujet'} — {self.statut}"


class MessageChat(models.Model):
    """
    Un message dans le chat IA — soit une question libre (contexte
    général), soit une question rattachée à un Sujet ou une Question
    de quiz précis. role distingue le message de l'élève de la
    réponse de l'IA ; les deux sont stockés comme des lignes
    successives pour reconstituer l'historique d'une conversation.
    """
    class Role(models.TextChoices):
        ELEVE = "ELEVE", "Élève"
        IA = "IA", "IA"

    device_id = models.CharField(max_length=100, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    sujet = models.ForeignKey(Sujet, on_delete=models.SET_NULL, null=True, blank=True)
    question = models.ForeignKey(Question, on_delete=models.SET_NULL, null=True, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices)
    contenu = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date_creation"]

    def __str__(self):
        return f"{self.role} — {self.contenu[:50]}"
