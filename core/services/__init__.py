"""
Couche SERVICES : les cas d'usage d'ExamIA.

Un service orchestre : il lit / écrit en base (modèles Django), applique
les règles du domaine et appelle l'IA à travers le port FournisseurIA.
Il ne connaît pas HTTP : pas de `request`, pas de `Response` ici.
"""
