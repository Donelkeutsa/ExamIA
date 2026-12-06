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
