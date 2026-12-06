"""
Import en masse des sujets d'examen (PDF) à partir d'une arborescence
de dossiers respectant la convention :

    <dossier_racine>/<CODE_CLASSE>/<CODE_SERIE>/<DOSSIER_MATIERE>/fichier.pdf

Exemple concret (structure réelle observée) :
    sujets_a_importer/Terminale/C/SVT-BAC/Cameroun-2018-SVT-Series-C-TI.pdf
    sujets_a_importer/Terminale/A4/Anglais-bac-A/Anglais-bac-A-2014.pdf

Contrairement à une version précédente de cette commande, LA MATIÈRE
n'est pas un code exact de dossier : elle est devinée par recherche de
mots-clés dans le nom du dossier (ex: "Anglais-bac-A" -> ANGLAIS,
"BACC&DCHIMIE" -> PHYSIQUE_CHIMIE, "SVT-BAD" -> SVT), ce qui tolère les
noms de dossiers "sales" typiques d'une collecte de sujets sur le web.

LA SESSION n'est pas non plus indiquée dans les dossiers : elle est
déduite automatiquement de la Classe, conformément au système
camerounais où le Probatoire se passe en Première et le Baccalauréat
en Terminale :
    PREMIERE  -> PROBATOIRE
    TERMINALE -> BAC

L'ANNÉE est extraite du NOM DU FICHIER (motif "19xx" ou "20xx"),
comme dans la version précédente.

Usage :
    python manage.py import_sujets_dossier /chemin/vers/sujets_a_importer
    python manage.py import_sujets_dossier /chemin/vers/sujets_a_importer --dry-run
"""

import re
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from core.models import Classe, Matiere, Serie, Sujet

EXTENSIONS_ACCEPTEES = {".pdf"}
MOTIF_ANNEE = re.compile(r"(19|20)\d{2}")

# Session déduite de la classe — vrai pour le système camerounais standard.
SESSION_PAR_CLASSE = {
    "PREMIERE": "PROBATOIRE",
    "TERMINALE": "BAC",
}

# Mots-clés recherchés (dans cet ordre) dans le nom du dossier de
# matière pour deviner à quelle Matiere il correspond. Le premier
# mot-clé trouvé comme sous-chaîne (insensible à la casse) l'emporte.
# Ajuste/complète cette liste si un dossier n'est pas reconnu.
MOTS_CLES_MATIERE = [
    ("PHILOSOPHIE", "PHILOSOPHIE"),
    ("PHILO", "PHILOSOPHIE"),
    ("FRANCAIS", "FRANCAIS"),
    ("HISTOIRE", "HIST_GEO"),
    ("GEOGRAPHIE", "HIST_GEO"),
    ("HIST", "HIST_GEO"),
    ("ANGLAIS", "ANGLAIS"),
    ("CITOYEN", "ECM"),
    ("ECM", "ECM"),
    ("EPS", "EPS"),
    ("LITTERATURE", "LITT_CULTURE_GEN"),
    ("CULTURE", "LITT_CULTURE_GEN"),
    ("LITT", "LITT_CULTURE_GEN"),
    ("MATHEMATIQUE", "MATHS"),
    ("MATH", "MATHS"),
    ("PHYSIQUE", "PHYSIQUE_CHIMIE"),
    ("CHIMIE", "PHYSIQUE_CHIMIE"),
    ("SVT", "SVT"),
    ("INFORMATIQUE", "INFORMATIQUE"),
    ("INFO", "INFORMATIQUE"),
    ("LANGUE VIVANTE", "LV2"),
    ("LV2", "LV2"),
    ("LANGUE FRANCAISE", "LANGUE_FR"),
]


def deviner_matiere_code(nom_dossier: str):
    nom_normalise = nom_dossier.upper()
    for mot_cle, code_matiere in MOTS_CLES_MATIERE:
        if mot_cle in nom_normalise:
            return code_matiere
    return None


class Command(BaseCommand):
    help = (
        "Importe des sujets PDF depuis une arborescence "
        "Classe/Serie/DossierMatiere/fichier.pdf "
        "(matière devinée par mot-clé, session déduite de la classe, "
        "année extraite du nom de fichier)"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "dossier_racine",
            type=str,
            help="Chemin du dossier racine contenant l'arborescence des sujets.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Analyse et affiche ce qui serait importé, sans rien écrire en base.",
        )

    def handle(self, *args, **options):
        racine = Path(options["dossier_racine"]).expanduser().resolve()
        dry_run = options["dry_run"]

        if not racine.is_dir():
            raise CommandError(f"Dossier introuvable : {racine}")

        classes = {c.code.upper(): c for c in Classe.objects.all()}
        series = {s.code.upper(): s for s in Serie.objects.all()}
        matieres = {m.code.upper(): m for m in Matiere.objects.all()}

        fichiers_pdf = [
            p for p in racine.rglob("*") if p.suffix.lower() in EXTENSIONS_ACCEPTEES
        ]

        if not fichiers_pdf:
            self.stdout.write(
                self.style.WARNING(f"Aucun fichier PDF trouvé sous {racine}")
            )
            return

        nb_crees = 0
        nb_maj = 0
        nb_ignores = 0

        for fichier in sorted(fichiers_pdf):
            # Chemin relatif attendu : CLASSE/SERIE/DOSSIER_MATIERE/fichier.pdf
            relatif = fichier.relative_to(racine)
            parties = relatif.parts

            if len(parties) != 4:
                self.stdout.write(
                    self.style.WARNING(
                        f"IGNORÉ (structure de dossier inattendue, "
                        f"Classe/Serie/DossierMatiere/fichier.pdf "
                        f"attendu, {len(parties)} niveau(x) trouvé(s)) : {relatif}"
                    )
                )
                nb_ignores += 1
                continue

            code_classe, code_serie, dossier_matiere, nom_fichier = parties
            code_classe_u = code_classe.upper()
            code_serie_u = code_serie.upper()

            erreurs = []
            classe = classes.get(code_classe_u)
            if classe is None:
                erreurs.append(f"Classe inconnue : '{code_classe}'")
            serie = series.get(code_serie_u)
            if serie is None:
                erreurs.append(f"Série inconnue : '{code_serie}'")

            code_matiere_devine = deviner_matiere_code(dossier_matiere)
            matiere = matieres.get(code_matiere_devine) if code_matiere_devine else None
            if matiere is None:
                erreurs.append(
                    f"Matière non reconnue dans le nom de dossier "
                    f"'{dossier_matiere}' (aucun mot-clé connu trouvé)"
                )

            session_u = SESSION_PAR_CLASSE.get(code_classe_u)
            if session_u is None:
                erreurs.append(
                    f"Impossible de déduire la session pour la classe "
                    f"'{code_classe}' (attendu PREMIERE ou TERMINALE)"
                )

            match_annee = MOTIF_ANNEE.search(fichier.stem)
            if match_annee is None:
                erreurs.append(
                    f"Aucune année détectée dans le nom du fichier '{nom_fichier}'"
                )

            if erreurs:
                self.stdout.write(
                    self.style.ERROR(f"IGNORÉ ({relatif}) : {' | '.join(erreurs)}")
                )
                nb_ignores += 1
                continue

            annee = int(match_annee.group())

            if dry_run:
                self.stdout.write(
                    f"[dry-run] {relatif} -> "
                    f"{classe.code} / {serie.code} / {matiere.code} / "
                    f"{session_u} / {annee}"
                )
                continue

            sujet, created = Sujet.objects.get_or_create(
                classe=classe,
                serie=serie,
                matiere=matiere,
                session=session_u,
                annee=annee,
            )

            with open(fichier, "rb") as f:
                sujet.fichier_sujet.save(fichier.name, File(f), save=True)

            if created:
                nb_crees += 1
                self.stdout.write(self.style.SUCCESS(f"Créé : {relatif}"))
            else:
                nb_maj += 1
                self.stdout.write(f"Mis à jour (fichier remplacé) : {relatif}")

        if not dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    f"\nTerminé : {nb_crees} sujet(s) créé(s), "
                    f"{nb_maj} mis à jour, {nb_ignores} ignoré(s)."
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"\n[dry-run] {nb_ignores} fichier(s) seraient ignorés "
                    f"sur {len(fichiers_pdf)} au total. Relance sans "
                    f"--dry-run pour importer réellement."
                )
            )
