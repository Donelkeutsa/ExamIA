from django.core.management.base import BaseCommand

from core.models import Classe, Matiere, Serie, SerieClasseMatiere

# Coefficients à titre indicatif V1 — à ajuster si tu as les grilles
# officielles précises par série. Non bloquant pour tester l'app.
#
# [CORRECTION 13/09/2026] Deux corrections suite à retour terrain :
# 1. "Français" n'est pas une matière réelle — les vraies matières sont
#    Philosophie, Langue Française et Littérature, présentes dans les
#    DEUX classes (pas d'exclusivité Première/Terminale comme en France).
# 2. Le tronc commun est le MÊME dans les 4 séries et les 2 classes,
#    y compris SVT et Informatique désormais partout (pas seulement
#    D et TI) — seule varie la matière de spécialité en plus du tronc
#    commun : Langue Vivante II pour A4, Physique-Chimie pour C/D/TI.
#    Les coefficients de SVT/Informatique dans les séries où ce n'est
#    pas la spécialité sont de pures estimations à corriger.
TRONC_COMMUN = [
    ("PHILOSOPHIE", 2), ("HIST_GEO", 2), ("ANGLAIS", 2), ("ECM", 1),
    ("EPS", 1), ("LITT_CULTURE_GEN", 2), ("LANGUE_FR", 2),
    ("SVT", 1), ("INFORMATIQUE", 1),
]
# NB : Mathématiques est volontairement HORS du tronc commun malgré sa
# présence dans les 4 séries — son coefficient varie fortement selon
# la série (bien plus élevé en C que dans les autres), contrairement
# aux matières ci-dessus dont le poids reste comparable partout.

PROGRAMME = {
    # (serie, classe): tronc commun + Mathématiques + spécialité de la série
    ("A4", "PREMIERE"): TRONC_COMMUN + [("MATHS", 2), ("LV2", 2)],
    ("A4", "TERMINALE"): TRONC_COMMUN + [("MATHS", 2), ("LV2", 2)],
    ("C", "PREMIERE"): TRONC_COMMUN + [("MATHS", 6), ("PHYSIQUE_CHIMIE", 5)],
    ("C", "TERMINALE"): TRONC_COMMUN + [("MATHS", 6), ("PHYSIQUE_CHIMIE", 5)],
    ("D", "PREMIERE"): TRONC_COMMUN + [("MATHS", 4), ("PHYSIQUE_CHIMIE", 4)],
    ("D", "TERMINALE"): TRONC_COMMUN + [("MATHS", 4), ("PHYSIQUE_CHIMIE", 4)],
    ("TI", "PREMIERE"): TRONC_COMMUN + [("MATHS", 4), ("PHYSIQUE_CHIMIE", 3)],
    ("TI", "TERMINALE"): TRONC_COMMUN + [("MATHS", 4), ("PHYSIQUE_CHIMIE", 3)],
}

CLASSES = [("PREMIERE", "Première"), ("TERMINALE", "Terminale")]

SERIES = [
    ("A4", "Série A4 — Littéraire"),
    ("C", "Série C — Mathématiques et Sciences Physiques"),
    ("D", "Série D — Mathématiques et Sciences de la Nature"),
    ("TI", "Série TI — Informatique"),
]

MATIERES = [
    ("PHILOSOPHIE", "Philosophie"),
    ("HIST_GEO", "Histoire-Géographie"),
    ("ANGLAIS", "Anglais"),
    ("LV2", "Langue Vivante II"),
    ("ECM", "Éducation à la Citoyenneté et à la Morale"),
    ("EPS", "Éducation Physique et Sportive"),
    ("LITT_CULTURE_GEN", "Littérature / Culture Générale"),
    ("LANGUE_FR", "Langue Française"),
    ("MATHS", "Mathématiques"),
    ("PHYSIQUE_CHIMIE", "Physique-Chimie"),
    ("SVT", "Sciences de la Vie et de la Terre"),
    ("INFORMATIQUE", "Informatique"),
]


class Command(BaseCommand):
    help = "Remplit la base avec les Classes/Séries/Matières/Programme validés pour la V1 d'ExamIA."

    def handle(self, *args, **options):
        classes = {}
        for code, nom in CLASSES:
            obj, created = Classe.objects.get_or_create(code=code, defaults={"nom": nom})
            classes[code] = obj
            self.stdout.write(f"{'Créée' if created else 'Existe déjà'} : Classe {nom}")

        series = {}
        for code, nom in SERIES:
            obj, created = Serie.objects.get_or_create(code=code, defaults={"nom": nom})
            series[code] = obj
            self.stdout.write(f"{'Créée' if created else 'Existe déjà'} : Série {code}")

        matieres = {}
        for code, nom in MATIERES:
            obj, created = Matiere.objects.get_or_create(code=code, defaults={"nom": nom})
            matieres[code] = obj
            self.stdout.write(f"{'Créée' if created else 'Existe déjà'} : Matière {nom}")

        count_scm = 0
        for (serie_code, classe_code), matiere_list in PROGRAMME.items():
            for matiere_code, coefficient in matiere_list:
                _, created = SerieClasseMatiere.objects.get_or_create(
                    serie=series[serie_code],
                    classe=classes[classe_code],
                    matiere=matieres[matiere_code],
                    defaults={"coefficient": coefficient},
                )
                if created:
                    count_scm += 1

        self.stdout.write(self.style.SUCCESS(
            f"\nTerminé : {len(classes)} classes, {len(series)} séries, "
            f"{len(matieres)} matières, {count_scm} lignes de programme créées."
        ))
