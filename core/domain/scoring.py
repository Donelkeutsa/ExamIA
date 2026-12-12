"""Règle métier : calcul de la note d'un quiz."""


def calculer_note_sur_20(nombre_correctes: int, nombre_questions: int) -> float:
    """
    Note sur 20, arrondie à 2 décimales. Un quiz sans question vaut 0
    (évite la division par zéro).
    """
    if nombre_questions <= 0:
        return 0
    return round((nombre_correctes / nombre_questions) * 20, 2)
