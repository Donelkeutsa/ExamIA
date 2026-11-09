from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import InteractionIA, MessageChat, SoumissionCorrection, Sujet
from .services_ia import (
    ErreurServiceIA,
    construire_prompt_correction,
    generer_correction,
    quota_restant,
)


class CorrigerReponseView(APIView):
    """
    POST /api/corrections/  (multipart/form-data) — nécessite un compte.
    Champs :
      - sujet (id, optionnel) : rattache la correction à un ancien
        sujet précis, pour donner du contexte à l'IA.
      - texte_reponse (optionnel) : réponse tapée au clavier.
      - image (fichier, optionnel) : photo de la copie manuscrite —
        Gemini la lit directement (multimodal), pas d'étape OCR séparée.
    Au moins texte_reponse OU image doit être fourni.
    """

    parser_classes = [MultiPartParser, FormParser, JSONParser]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        GET /api/corrections/
        Liste les corrections déjà obtenues par le compte connecté —
        utilisé par l'écran dédié "Correction", qui doit rester
        strictement centré sur sujet+corrigé, sans le bruit d'une
        conversation.
        """
        soumissions = (
            SoumissionCorrection.objects.filter(user=request.user)
            .select_related("sujet", "sujet__matiere", "sujet__serie", "sujet__classe")
            .order_by("-date_creation")
        )

        def label_sujet(s):
            if not s.sujet:
                return None
            return (
                f"{s.sujet.matiere.nom} — {s.sujet.get_session_display()} "
                f"{s.sujet.annee} ({s.sujet.serie.code})"
            )

        return Response(
            [
                {
                    "id": s.id,
                    "sujet_id": s.sujet_id,
                    "sujet_label": label_sujet(s),
                    "texte_reponse": s.texte_reponse,
                    "a_une_image": bool(s.image),
                    "correction_ia": s.correction_ia,
                    "statut": s.statut,
                    "date_creation": s.date_creation,
                }
                for s in soumissions
            ]
        )

    def post(self, request):
        texte_reponse = request.data.get("texte_reponse") or None
        image_file = request.FILES.get("image")

        if not texte_reponse and not image_file:
            return Response(
                {"erreur": "Fournis au moins une réponse texte ou une photo."},
                status=400,
            )

        autorise, utilises, limite = quota_restant(request.user)
        if not autorise:
            return Response(
                {
                    "erreur": f"Quota quotidien atteint ({utilises}/{limite}). Réessaie demain.",
                    "quota": {"utilises": utilises, "limite": limite},
                },
                status=429,
            )

        sujet = None
        sujet_id = request.data.get("sujet")
        if sujet_id:
            sujet = Sujet.objects.filter(id=sujet_id).first()

        soumission = SoumissionCorrection.objects.create(
            user=request.user,
            sujet=sujet,
            texte_reponse=texte_reponse,
            image=image_file,
        )

        image_bytes = None
        image_mime_type = None
        if image_file:
            image_file.seek(0)
            image_bytes = image_file.read()
            image_mime_type = image_file.content_type or "image/jpeg"

        prompt = construire_prompt_correction(
            sujet=sujet,
            texte_reponse=texte_reponse,
            a_une_image=bool(image_file),
        )

        sujet_pdf_bytes = None
        if sujet and sujet.fichier_sujet:
            try:
                sujet.fichier_sujet.open("rb")
                sujet_pdf_bytes = sujet.fichier_sujet.read()
            finally:
                sujet.fichier_sujet.close()

        try:
            correction = generer_correction(
                prompt,
                image_bytes=image_bytes,
                image_mime_type=image_mime_type,
                sujet_pdf_bytes=sujet_pdf_bytes,
            )
        except ErreurServiceIA as exc:
            soumission.statut = SoumissionCorrection.Statut.ERREUR
            soumission.save(update_fields=["statut"])
            return Response({"erreur": str(exc)}, status=503)

        soumission.correction_ia = correction
        soumission.statut = SoumissionCorrection.Statut.TERMINEE
        soumission.save(update_fields=["correction_ia", "statut"])

        InteractionIA.objects.create(
            user=request.user,
            type_interaction=InteractionIA.TypeInteraction.CORRECTION,
            prompt=prompt,
            reponse=correction,
        )

        # On journalise aussi la correction comme deux messages de chat
        # (élève / IA), pour qu'elle apparaisse dans le même fil de
        # discussion unifié que les questions libres sur ce sujet —
        # sans ça, l'élève verrait deux historiques séparés et
        # incohérents pour la même conversation.
        message_eleve = texte_reponse if texte_reponse else "[Photo de ma réponse envoyée pour correction]"
        MessageChat.objects.create(
            user=request.user, sujet=sujet,
            role=MessageChat.Role.ELEVE, contenu=message_eleve,
        )
        MessageChat.objects.create(
            user=request.user, sujet=sujet,
            role=MessageChat.Role.IA, contenu=correction,
        )

        _, utilises_apres, limite = quota_restant(request.user)
        return Response(
            {
                "id": soumission.id,
                "correction": correction,
                "quota": {
                    "utilises": utilises_apres,
                    "limite": limite,
                    "restant": limite - utilises_apres,
                },
            }
        )