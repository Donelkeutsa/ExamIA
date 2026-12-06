"""Lecture du quota IA d'un élève (compte les appels du jour en base)."""

from django.conf import settings
from django.utils import timezone

from core.domain.quota import EtatQuota
from core.models import InteractionIA

TYPES_SOUMIS_AU_QUOTA = [
    InteractionIA.TypeInteraction.CORRECTION,
    InteractionIA.TypeInteraction.QUESTION_LIBRE,
]


def etat_quota(user) -> EtatQuota:
    """
    Les explications servies depuis le cache ne comptent pas : elles ne
    déclenchent aucun appel réel à l'IA.
    """
    utilises = InteractionIA.objects.filter(
        user=user,
        date_creation__date=timezone.localdate(),
        type_interaction__in=TYPES_SOUMIS_AU_QUOTA,
    ).count()
    return EtatQuota(utilises=utilises, limite=getattr(settings, "QUOTA_IA_QUOTIDIEN", 10))
