"""Cas d'usage : soumettre un quiz, calcul de la note, révélation des bonnes réponses."""

from core.models import ReponseUtilisateur, Resultat


def test_score_et_corrections(api_eleve, programme):
    (q1, b1, f1), (q2, b2, f2), (q3, _, _) = programme["questions"]
    r = api_eleve.post(
        "/api/resultats/",
        {
            "quiz_id": programme["quiz"].id,
            "reponses": [
                {"question_id": q1.id, "option_id": b1.id},
                {"question_id": q2.id, "option_id": f2.id},
                {"question_id": q3.id, "option_id": None},
            ],
        },
        format="json",
    )
    assert r.status_code == 200
    body = r.json()
    assert (body["score"], body["nombre_correctes"], body["nombre_questions"]) == (6.67, 1, 3)
    assert body["corrections"][1]["bonne_option_texte"] == "4"
    assert ReponseUtilisateur.objects.count() == 3

    historique = api_eleve.get("/api/resultats/").json()
    assert historique[0]["label"] == "Quiz Maths"


def test_mode_lot_melange_par_matiere(api_eleve, programme):
    q, bonne, _ = programme["questions"][0]
    r = api_eleve.post(
        "/api/resultats/",
        {
            "classe_id": programme["classe"].id, "serie_id": programme["serie"].id,
            "matiere_id": programme["matiere"].id,
            "reponses": [{"question_id": q.id, "option_id": bonne.id}],
        },
        format="json",
    )
    assert r.json()["score"] == 20
    assert Resultat.objects.get().quiz is None


def test_donnees_invalides(api_eleve, programme):
    q1, _, _ = programme["questions"][0]
    _, bonne_q2, _ = programme["questions"][1]
    cas = [
        ({"reponses": []}, 400),
        ({"quiz_id": 999, "reponses": [{"question_id": q1.id}]}, 404),
        ({"reponses": [{"question_id": q1.id}]}, 400),  # ni quiz ni classe/série/matière
        ({"quiz_id": programme["quiz"].id, "reponses": [{"question_id": 999}]}, 400),
        (  # option qui appartient à une autre question
            {"quiz_id": programme["quiz"].id, "reponses": [{"question_id": q1.id, "option_id": bonne_q2.id}]},
            400,
        ),
    ]
    for donnees, code in cas:
        assert api_eleve.post("/api/resultats/", donnees, format="json").status_code == code
    assert Resultat.objects.count() == 0
