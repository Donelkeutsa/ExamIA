"""Interface publique : catalogue (classes, séries, matières, sujets, quiz) et pool de questions."""


def test_catalogue_public(api, programme, sujet_pdf):
    for url in ["/api/classes/", "/api/series/", "/api/matieres/", "/api/programme/", "/api/sujets/", "/api/quiz/"]:
        assert api.get(url).status_code == 200, url

    detail = api.get(f"/api/quiz/{programme['quiz'].id}/").json()
    assert len(detail["questions"]) == 3


def test_pool_de_questions_par_matiere(api, programme):
    p = programme
    r = api.get(f"/api/quiz/pool/?classe={p['classe'].id}&serie={p['serie'].id}&matiere={p['matiere'].id}")
    assert r.status_code == 200
