"""
Intégration de l'IA (Google Gemini) pour la génération d'explications
pédagogiques. Isolé dans son propre module pour rester facile à tester
et à remplacer si on change de fournisseur d'IA plus tard (cf. décision
V1 : coût des appels IA à surveiller).

Utilise le SDK `google-genai` (pip install google-genai) — PAS l'ancien
`google-generativeai`, qui est officiellement déprécié par Google.
"""

import json
import logging
import os

from django.conf import settings
from django.utils import timezone
from google import genai
from google.genai import types

from .models import InteractionIA

MODELE_GEMINI = "gemini-3.6-flash"  # gemini-2.5-flash a été retiré pour les nouveaux comptes (message d'erreur Google, sept. 2026)

logger = logging.getLogger(__name__)


class ErreurServiceIA(Exception):
    """Levée quand l'appel à l'IA échoue (clé manquante, quota, réseau...)."""


def _message_erreur_propre(exc, contexte=""):
    """
    Traduit une exception technique (souvent un gros bloc JSON brut
    renvoyé par le SDK Gemini) en message court et compréhensible côté
    élève. Le détail technique complet part dans les logs serveur —
    jamais dans la réponse à l'app, qui l'afficherait telle quelle.
    """
    logger.error("Échec appel Gemini (%s) : %s", contexte, exc)
    texte = str(exc)
    if "RESOURCE_EXHAUSTED" in texte or "429" in texte:
        return (
            "Le service IA a atteint sa limite d'utilisation pour le "
            "moment. Réessaie un peu plus tard."
        )
    if "UNAVAILABLE" in texte or "503" in texte:
        return (
            "Le service IA est temporairement surchargé. Réessaie dans "
            "quelques instants."
        )
    if "DEADLINE" in texte or "timeout" in texte.lower():
        return "Le service IA a mis trop de temps à répondre. Réessaie."
    return "Le service IA est momentanément indisponible. Réessaie plus tard."


def _get_client():
    api_key = getattr(settings, "GEMINI_API_KEY", None) or os.environ.get(
        "GEMINI_API_KEY"
    )
    if not api_key or api_key == "COLLE_TA_CLE_GEMINI_ICI":
        raise ErreurServiceIA(
            "GEMINI_API_KEY n'est pas configurée (dans settings.py ou "
            "en variable d'environnement)."
        )
    return genai.Client(api_key=api_key)


def construire_prompt_explication(question, option_choisie_texte=None):
    """
    Construit le prompt envoyé à l'IA pour expliquer une question de
    quiz. Inclut le contexte (matière, niveau) pour une explication
    adaptée au programme camerounais du secondaire.
    """
    matiere = question.quiz.matiere.nom
    classe = question.quiz.classe.nom
    serie = question.quiz.serie.code

    options_texte = "\n".join(
        f"- {opt.texte}" + (" (BONNE RÉPONSE)" if opt.est_correcte else "")
        for opt in question.options.all()
    )

    prompt = (
        f"Tu es un professeur de {matiere} pour un élève de {classe} "
        f"série {serie} au Cameroun, qui prépare le Probatoire/Baccalauréat.\n\n"
        f"Question posée à l'élève :\n{question.enonce}\n\n"
        f"Options proposées :\n{options_texte}\n\n"
    )

    if option_choisie_texte:
        prompt += f"L'élève a répondu : \"{option_choisie_texte}\"\n\n"

    prompt += (
        "Explique en français, de façon claire et concise (4 à 6 phrases "
        "maximum), pourquoi la bonne réponse est correcte. Si l'élève a "
        "choisi une mauvaise réponse, explique aussi brièvement pourquoi "
        "ce choix est incorrect. Adapte le niveau d'explication à un "
        "élève de lycée. Ne répète pas l'énoncé, va directement à "
        "l'explication."
    )
    return prompt


def generer_explication(prompt):
    """
    Appelle l'API Gemini et renvoie le texte généré.
    Lève ErreurServiceIA en cas d'échec (clé absente, réseau, quota...).
    """
    client = _get_client()
    try:
        reponse = client.models.generate_content(
            model=MODELE_GEMINI,
            contents=prompt,
        )
        return reponse.text.strip()
    except ErreurServiceIA:
        raise
    except Exception as exc:  # noqa: BLE001 — on veut capturer toute erreur du SDK
        raise ErreurServiceIA(_message_erreur_propre(exc, "explication")) from exc


# ------------------------------------------------------------
# QUOTA — un appareil ne peut déclencher qu'un nombre limité
# d'appels IA "coûteux" (correction + question libre) par jour.
# Les explications servies depuis le cache ne comptent pas : elles
# ne déclenchent aucun appel réel à l'IA.
# ------------------------------------------------------------

TYPES_SOUMIS_AU_QUOTA = [
    InteractionIA.TypeInteraction.CORRECTION,
    InteractionIA.TypeInteraction.QUESTION_LIBRE,
]


def quota_restant(user):
    """
    Renvoie (autorise: bool, utilises: int, limite: int) pour cet
    utilisateur, sur la journée en cours.
    """
    limite = getattr(settings, "QUOTA_IA_QUOTIDIEN", 10)
    aujourdhui = timezone.localdate()
    utilises = InteractionIA.objects.filter(
        user=user,
        date_creation__date=aujourdhui,
        type_interaction__in=TYPES_SOUMIS_AU_QUOTA,
    ).count()
    return (utilises < limite, utilises, limite)


# ------------------------------------------------------------
# CORRECTION DE RÉPONSE (texte et/ou photo de copie manuscrite)
# ------------------------------------------------------------

def construire_prompt_correction(sujet=None, texte_reponse=None, a_une_image=False):
    contexte = ""
    if sujet:
        contexte = (
            f"Sujet d'examen concerné : {sujet.matiere.nom}, {sujet.classe.nom} "
            f"série {sujet.serie.code}, session {sujet.get_session_display()} "
            f"{sujet.annee}.\n\n"
        )
        if sujet.fichier_sujet:
            contexte += (
                "Le PDF du sujet original est joint ci-après — il contient "
                "les VRAIES questions posées à l'examen. Base ta correction "
                "sur ces questions précises, pas sur des questions "
                "génériques du même thème.\n\n"
            )

    prompt = (
        "Tu es un professeur qui corrige la copie d'un élève camerounais "
        "de l'enseignement secondaire, qui prépare le Probatoire/Baccalauréat.\n\n"
        f"{contexte}"
    )

    if a_une_image:
        prompt += (
            "La réponse de l'élève est fournie en photo ci-jointe (copie "
            "manuscrite). Lis-la attentivement avant de corriger — si "
            "certains passages sont illisibles, dis-le plutôt que "
            "d'inventer leur contenu.\n\n"
        )

    if texte_reponse:
        prompt += f"Réponse de l'élève :\n{texte_reponse}\n\n"

    prompt += (
        "Corrige cette réponse comme le ferait un professeur bienveillant "
        "mais rigoureux : signale ce qui est juste, ce qui est faux ou "
        "incomplet, et donne une appréciation générale en 6 à 10 phrases "
        "maximum. Termine par une estimation de note sur 20 si le contenu "
        "fourni permet raisonnablement d'en donner une. Réponds en français."
    )
    return prompt


def generer_correction(
    prompt,
    image_bytes=None,
    image_mime_type=None,
    sujet_pdf_bytes=None,
):
    """
    Comme generer_explication, mais accepte en plus :
    - une image en multimodal (photo de la copie manuscrite) ;
    - le PDF du sujet original (pour que l'IA voie les VRAIES questions
      posées, sans quoi elle corrige à l'aveugle sur la seule base du
      texte de l'élève, sans jamais savoir ce qui était demandé).
    """
    client = _get_client()
    contenu = [prompt]
    if sujet_pdf_bytes:
        contenu.append(
            types.Part.from_bytes(
                data=sujet_pdf_bytes, mime_type="application/pdf"
            )
        )
    if image_bytes:
        contenu.append(
            types.Part.from_bytes(data=image_bytes, mime_type=image_mime_type)
        )
    try:
        reponse = client.models.generate_content(
            model=MODELE_GEMINI,
            contents=contenu,
        )
        return reponse.text.strip()
    except ErreurServiceIA:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ErreurServiceIA(_message_erreur_propre(exc, "correction")) from exc


# ------------------------------------------------------------
# CHAT — questions libres ou liées à un sujet/quiz précis
# ------------------------------------------------------------

def construire_prompt_chat(message, historique=None, sujet=None, question=None):
    contexte = ""
    if question:
        contexte = f"Contexte : l'élève travaille sur la question « {question.enonce} ».\n\n"
    elif sujet:
        contexte = (
            f"Contexte : l'élève travaille sur un sujet de {sujet.matiere.nom}, "
            f"{sujet.classe.nom} série {sujet.serie.code}.\n\n"
        )
        if sujet.fichier_sujet:
            contexte += (
                "Le PDF du sujet original est joint ci-après — il contient "
                "les vraies questions de l'épreuve. Appuie-toi dessus pour "
                "répondre, plutôt que de demander à l'élève de te "
                "retranscrire l'énoncé.\n\n"
            )

    historique_texte = ""
    if historique:
        for m in historique:
            role = "Élève" if m.role == "ELEVE" else "Toi"
            historique_texte += f"{role} : {m.contenu}\n"

    prompt = (
        "Tu es un professeur particulier bienveillant qui aide un élève "
        "camerounais du secondaire à préparer le Probatoire/Baccalauréat. "
        "Réponds toujours en français, de façon claire et concise (quelques "
        "phrases, sauf si l'élève demande explicitement plus de détails).\n\n"
        f"{contexte}"
    )
    if historique_texte:
        prompt += f"Historique récent de la conversation :\n{historique_texte}\n"
    prompt += f"Nouvelle question de l'élève : {message}"
    return prompt


def generer_reponse_chat(prompt, sujet_pdf_bytes=None):
    client = _get_client()
    contenu = [prompt]
    if sujet_pdf_bytes:
        contenu.append(
            types.Part.from_bytes(
                data=sujet_pdf_bytes, mime_type="application/pdf"
            )
        )
    try:
        reponse = client.models.generate_content(
            model=MODELE_GEMINI,
            contents=contenu,
        )
        return reponse.text.strip()
    except ErreurServiceIA:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ErreurServiceIA(_message_erreur_propre(exc, "chat")) from exc


# ------------------------------------------------------------
# GÉNÉRATION DE QUIZ — à partir du PDF d'un sujet déjà importé
# ------------------------------------------------------------

def generer_quiz_depuis_sujet(sujet_pdf_bytes, sujet=None):
    """
    Génère un jeu de questions à choix multiples à partir du PDF d'un
    sujet, sous forme de JSON structuré.

    [sujet] (optionnel mais fortement recommandé) : l'objet Sujet
    d'origine — sert à donner à l'IA le contexte classe/série/matière
    exact, pour calibrer le niveau et la pertinence des questions
    (ex : une question de Maths série C n'a pas le même niveau
    attendu qu'en série A4).

    Renvoie une liste de dicts {enonce, options (4), index_correct,
    explication}. Lève ErreurServiceIA si l'appel échoue, ou
    ValueError si la réponse ne respecte pas le format attendu (dans
    les deux cas, à l'appelant de décider de sauter ce sujet et
    continuer avec le suivant plutôt que d'interrompre tout un lot).
    """
    client = _get_client()

    contexte = ""
    if sujet:
        contexte = (
            f"Contexte précis : {sujet.matiere.nom}, {sujet.classe.nom} "
            f"série {sujet.serie.code}, session {sujet.get_session_display()} "
            f"{sujet.annee}. Calibre le niveau de difficulté et le "
            f"vocabulaire des questions pour CETTE classe et CETTE série "
            f"précisément (le niveau attendu diffère par exemple entre "
            f"Première et Terminale, ou entre une série littéraire et "
            f"une série scientifique).\n\n"
        )

    prompt = (
        "Tu es un enseignant camerounais qui prépare des questions à "
        "choix multiples à partir d'une épreuve d'examen "
        "(Probatoire/Baccalauréat).\n\n"
        f"{contexte}"
        "Lis le PDF du sujet ci-joint et génère entre 4 et 8 questions "
        "à choix multiples qui testent la compréhension des notions "
        "abordées dans ce sujet (pas forcément les questions exactes "
        "de l'épreuve elle-même, mais du même niveau et sur les mêmes "
        "thèmes).\n\n"
        "Réponds UNIQUEMENT avec un objet JSON valide, sans texte "
        "avant ni après, au format exact suivant :\n"
        '{"questions": [{"enonce": "...", "options": ["...", "...", '
        '"...", "..."], "index_correct": 0, "explication": "..."}]}\n\n'
        "Contraintes strictes : exactement 4 options par question, "
        "index_correct est un entier entre 0 et 3 (indice de la bonne "
        "réponse dans le tableau options), explication en 1 à 2 "
        "phrases, le tout entièrement en français."
    )
    contenu = [
        prompt,
        types.Part.from_bytes(data=sujet_pdf_bytes, mime_type="application/pdf"),
    ]
    try:
        reponse = client.models.generate_content(
            model=MODELE_GEMINI,
            contents=contenu,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        texte = reponse.text.strip()
    except Exception as exc:  # noqa: BLE001
        raise ErreurServiceIA(
            f"Échec de l'appel à Gemini (génération quiz) : {exc}"
        ) from exc

    try:
        data = json.loads(texte)
        questions = data["questions"]
        if not isinstance(questions, list) or not questions:
            raise ValueError("Aucune question dans la réponse IA.")
        for q in questions:
            if len(q.get("options", [])) != 4:
                raise ValueError(f"Une question n'a pas 4 options : {q}")
            if not (0 <= q.get("index_correct", -1) <= 3):
                raise ValueError(f"index_correct invalide : {q}")
        return questions
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(
            f"Réponse IA mal formée ({exc}). Début de la réponse reçue : "
            f"{texte[:300]!r}"
        ) from exc


# ------------------------------------------------------------
# EXTRACTION DU CONTENU D'UN SUJET — pour l'afficher directement
# dans la conversation (l'élève lit et répond sans quitter le fil).
# ------------------------------------------------------------

def extraire_contenu_sujet(sujet_pdf_bytes):
    """
    Transcrit fidèlement le texte d'un sujet d'examen (PDF) — utilisé
    une seule fois par sujet (résultat mis en cache sur Sujet.contenu_extrait),
    jamais par élève.
    """
    client = _get_client()
    prompt = (
        "Transcris fidèlement l'intégralité du texte de ce sujet "
        "d'examen (consignes, énoncés, questions), tel qu'il apparaît "
        "dans le document, sans le résumer ni l'interpréter et sans "
        "rajouter aucun commentaire de ta part.\n\n"
        "Mets-le en forme en Markdown propre et sobre : "
        "## pour les titres de grandes parties seulement (pas de "
        "mise en gras excessive du texte courant), et un vrai "
        "tableau Markdown (colonnes séparées par des |, ligne "
        "d'en-tête suivie d'une ligne de tirets) si le sujet en "
        "contient un. Réponds uniquement avec le texte transcrit, "
        "rien d'autre avant ou après."
    )
    contenu = [
        prompt,
        types.Part.from_bytes(data=sujet_pdf_bytes, mime_type="application/pdf"),
    ]
    try:
        reponse = client.models.generate_content(model=MODELE_GEMINI, contents=contenu)
        return reponse.text.strip()
    except Exception as exc:  # noqa: BLE001
        raise ErreurServiceIA(
            _message_erreur_propre(exc, "extraction sujet")
        ) from exc