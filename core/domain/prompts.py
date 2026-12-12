"""
Construction des prompts envoyés à l'IA.

Le domaine ne connaît pas les modèles Django : il reçoit des objets
simples (dataclasses). C'est la couche services qui fait la conversion.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class OptionReponse:
    texte: str
    est_correcte: bool


@dataclass(frozen=True)
class ContexteQuestion:
    matiere: str
    classe: str
    serie: str
    enonce: str
    options: list[OptionReponse] = field(default_factory=list)


@dataclass(frozen=True)
class ContexteSujet:
    matiere: str
    classe: str
    serie: str
    session: str
    annee: int
    a_un_pdf: bool


def construire_prompt_explication(
    contexte: ContexteQuestion, option_choisie_texte: str | None = None
) -> str:
    """
    Prompt pour expliquer une question de quiz, adapté au programme
    camerounais du secondaire (Probatoire / Baccalauréat).
    """
    options_texte = "\n".join(
        f"- {opt.texte}" + (" (BONNE RÉPONSE)" if opt.est_correcte else "")
        for opt in contexte.options
    )

    prompt = (
        f"Tu es un professeur de {contexte.matiere} pour un élève de "
        f"{contexte.classe} série {contexte.serie} au Cameroun, qui prépare "
        f"le Probatoire/Baccalauréat.\n\n"
        f"Question posée à l'élève :\n{contexte.enonce}\n\n"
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


def construire_prompt_correction(
    sujet: ContexteSujet | None = None,
    texte_reponse: str | None = None,
    a_une_image: bool = False,
) -> str:
    """Prompt pour corriger la réponse d'un élève (texte et/ou photo)."""
    contexte = ""
    if sujet:
        contexte = (
            f"Sujet d'examen concerné : {sujet.matiere}, {sujet.classe} "
            f"série {sujet.serie}, session {sujet.session} "
            f"{sujet.annee}.\n\n"
        )
        if sujet.a_un_pdf:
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


# ------------------------------------------------------------
# CHAT
# ------------------------------------------------------------


@dataclass(frozen=True)
class MessageHistorique:
    de_l_eleve: bool
    contenu: str


@dataclass(frozen=True)
class ContexteChatSujet:
    matiere: str
    classe: str
    serie: str
    a_un_pdf: bool


def construire_prompt_chat(
    message: str,
    historique: list[MessageHistorique] | None = None,
    sujet: ContexteChatSujet | None = None,
    enonce_question: str | None = None,
) -> str:
    """Prompt pour répondre à l'élève dans le chat, avec l'historique récent."""
    contexte = ""
    if enonce_question:
        contexte = f"Contexte : l'élève travaille sur la question « {enonce_question} ».\n\n"
    elif sujet:
        contexte = (
            f"Contexte : l'élève travaille sur un sujet de {sujet.matiere}, "
            f"{sujet.classe} série {sujet.serie}.\n\n"
        )
        if sujet.a_un_pdf:
            contexte += (
                "Le PDF du sujet original est joint ci-après — il contient "
                "les vraies questions de l'épreuve. Appuie-toi dessus pour "
                "répondre, plutôt que de demander à l'élève de te "
                "retranscrire l'énoncé.\n\n"
            )

    historique_texte = ""
    for m in historique or []:
        role = "Élève" if m.de_l_eleve else "Toi"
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


PROMPT_EXTRACTION_SUJET = (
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


def libelle_conversation(libelle_sujet: str | None, enonce_question: str | None) -> str:
    """Titre affiché dans la liste des conversations."""
    if libelle_sujet:
        return libelle_sujet
    if enonce_question:
        return enonce_question[:60]
    return "Discussion libre"
