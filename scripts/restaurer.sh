#!/bin/sh
# Restaure la base et les médias depuis une sauvegarde de scripts/sauvegarde.sh.
# ATTENTION : remplace tout le contenu actuel du site (pages, actualités, photos, comptes).
#
# Usage (depuis le dossier du projet) :
#   ./scripts/restaurer.sh                       liste les sauvegardes disponibles
#   ./scripts/restaurer.sh 2026-12-16_0230       restaure celle-ci (confirmation demandée)
# Sauvegardes situées ailleurs que dans ./backups : DOSSIER_SAUVEGARDE=/chemin ./scripts/restaurer.sh ...
set -eu
cd "$(dirname "$0")/.."
DOSSIER="${DOSSIER_SAUVEGARDE:-./backups}"

if [ $# -eq 0 ]; then
  echo "Sauvegardes disponibles dans $DOSSIER :"
  ls "$DOSSIER" | sed -n 's/^base_\(.*\)\.dump$/  \1/p' | sort
  exit 0
fi
DATE=$1
BASE="$DOSSIER/base_$DATE.dump"
MEDIAS="$DOSSIER/medias_$DATE.tar.gz"
[ -f "$BASE" ] || { echo "Introuvable : $BASE"; exit 1; }
[ -f "$MEDIAS" ] || { echo "Introuvable : $MEDIAS"; exit 1; }

if [ "${CONFIRMER:-}" != "OUI" ]; then
  printf "Le contenu actuel du site sera remplacé par la sauvegarde du %s. Taper OUI pour continuer : " "$DATE"
  read -r REPONSE
  [ "$REPONSE" = "OUI" ] || { echo "Abandon, rien n'a été modifié."; exit 1; }
fi

echo "1/4 Arrêt de l'application (Nginx affiche la page de maintenance)"
docker compose up -d --wait db redis
docker compose stop app

echo "2/4 Restauration de la base"
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' < "$BASE"

echo "3/4 Restauration des médias"
docker compose run --rm -T --no-deps --user 0 -v "$(realpath "$DOSSIER")":/sauvegarde:ro app sh -c \
  "find /app/media -mindepth 1 -delete && tar -xzf /sauvegarde/medias_$DATE.tar.gz -C /app && chown -R sogeb:sogeb /app/media"

echo "4/4 Migrations éventuelles et redémarrage"
docker compose run --rm -T app python manage.py migrate --noinput
docker compose exec -T redis redis-cli FLUSHALL > /dev/null
docker compose up -d app nginx
echo "Restauration terminée. Vérifier l'accueil, une actualité et l'administration."
