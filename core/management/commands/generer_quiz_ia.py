import time

from django.core.management.base import BaseCommand
from django.db import transaction

from core.domain.exceptions import ErreurServiceIA
from core.infrastructure.gemini import generer_quiz_depuis_sujet
from core.models import InteractionIA, Question, Quiz, ReponseOption, Sujet


class Command(BaseCommand):
    help = (
        "Génère automatiquement des quiz (questions à choix multiples) à "
        "partir des sujets PDF déjà importés, via Gemini. Ne retraite "
        "jamais un sujet qui a déjà un quiz — relançable sans risque de "
        "doublons."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--limite",
            type=int,
            default=None,
            help="Nombre maximum de sujets à traiter (par défaut : tous).",
        )
        parser.add_argument(
            "--pause",
            type=float,
            default=2.0,
            help="Pause en secondes entre deux appels IA (défaut : 2s), "
            "pour ne pas saturer le quota/débit de l'API Gemini.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Liste les sujets qui seraient traités, sans appeler "
            "l'IA ni rien créer en base.",
        )

    def handle(self, *args, **options):
        limite = options["limite"]
        pause = options["pause"]
        dry_run = options["dry_run"]

        sujets_sans_quiz = (
            Sujet.objects.filter(quiz__isnull=True)
            .exclude(fichier_sujet="")
            .select_related("matiere", "classe", "serie")
            .order_by("classe__code", "serie__code", "matiere__nom", "annee")
        )
        if limite:
            sujets_sans_quiz = sujets_sans_quiz[:limite]

        total = sujets_sans_quiz.count()
        self.stdout.write(f"{total} sujet(s) sans quiz à traiter.")

        if dry_run:
            for s in sujets_sans_quiz:
                self.stdout.write(f"[dry-run] {s}")
            self.stdout.write(
                self.style.WARNING("Dry-run terminé, rien n'a été créé.")
            )
            return

        reussis = 0
        echecs = 0

        for i, sujet in enumerate(sujets_sans_quiz, start=1):
            self.stdout.write(f"[{i}/{total}] {sujet} ...")
            try:
                sujet.fichier_sujet.open("rb")
                pdf_bytes = sujet.fichier_sujet.read()
                sujet.fichier_sujet.close()

                questions_data = generer_quiz_depuis_sujet(pdf_bytes, sujet=sujet)

                with transaction.atomic():
                    quiz = Quiz.objects.create(
                        titre=(
                            f"{sujet.matiere.nom} — "
                            f"{sujet.get_session_display()} {sujet.annee} "
                            f"({sujet.serie.code})"
                        ),
                        type=Quiz.TypeQuiz.SUJET,
                        sujet=sujet,
                        matiere=sujet.matiere,
                        classe=sujet.classe,
                        serie=sujet.serie,
                    )
                    for ordre, q in enumerate(questions_data):
                        question = Question.objects.create(
                            quiz=quiz,
                            enonce=q["enonce"],
                            explication=q.get("explication", ""),
                            ordre=ordre,
                        )
                        for opt_ordre, texte_option in enumerate(q["options"]):
                            ReponseOption.objects.create(
                                question=question,
                                texte=texte_option,
                                est_correcte=(opt_ordre == q["index_correct"]),
                                ordre=opt_ordre,
                            )

                InteractionIA.objects.create(
                    type_interaction=InteractionIA.TypeInteraction.GENERATION_QUIZ,
                    prompt=f"Génération quiz pour sujet #{sujet.id} ({sujet})",
                    reponse=f"{len(questions_data)} questions créées",
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f"  -> Quiz créé avec {len(questions_data)} questions."
                    )
                )
                reussis += 1

            except (ErreurServiceIA, ValueError) as exc:
                self.stdout.write(self.style.ERROR(f"  -> ÉCHEC : {exc}"))
                echecs += 1
                if "PerDay" in str(exc) and "RESOURCE_EXHAUSTED" in str(exc):
                    self.stdout.write("")
                    self.stdout.write(
                        self.style.WARNING(
                            "Plafond QUOTIDIEN Gemini atteint (pas un simple "
                            "délai à attendre) — arrêt du lot ici plutôt que "
                            "de continuer à échouer sur chaque sujet restant. "
                            "Relance cette commande demain, ou active la "
                            "facturation sur aistudio.google.com pour lever "
                            "la limite."
                        )
                    )
                    break
            except Exception as exc:  # noqa: BLE001
                # Filet de sécurité : même une erreur totalement
                # inattendue sur UN sujet ne doit pas faire perdre le
                # travail déjà fait sur les précédents.
                self.stdout.write(
                    self.style.ERROR(f"  -> ERREUR INATTENDUE : {exc}")
                )
                echecs += 1

            if pause and i < total:
                time.sleep(pause)

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(f"Terminé : {reussis} quiz créés, {echecs} échec(s).")
        )
