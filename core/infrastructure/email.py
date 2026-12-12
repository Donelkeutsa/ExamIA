"""Adaptateur e-mail : implémente le port EnvoyeurEmail avec Django (SMTP Gmail)."""

from django.core.mail import send_mail


class EnvoyeurEmailDjango:
    def envoyer(self, destinataire: str, sujet: str, corps: str) -> None:
        send_mail(
            subject=sujet,
            message=corps,
            from_email=None,  # utilise DEFAULT_FROM_EMAIL
            recipient_list=[destinataire],
        )
