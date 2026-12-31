#!/bin/sh
# Point d'entrée du conteneur : applique les migrations puis lance la commande (gunicorn).
set -e

echo "Application des migrations..."
python manage.py migrate --noinput

exec "$@"
