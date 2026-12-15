#!/bin/sh
# Reprise du contenu d'un autre site SOGEB (site de test, poste de développement) lors de la première mise en service.
# ATTENTION : vide la base du serveur avant l'import.
#
# Sur le poste d'origine (dossier du projet) :
#   python manage.py dumpdata --natural-foreign --indent 1 -e contenttypes -e auth.permission -e sessions -e axes \
#     -e wagtailsearch -e wagtailcore.referenceindex -e wagtailcore.pagelogentry -e wagtailimages.rendition \
#     -e supervision.incident -e wagtailforms.formsubmission -o contenu.json
#   tar -czf medias.tar.gz --exclude media/images media
# Sur le serveur :
#   ./scripts/importer_contenu.sh ~/contenu.json ~/medias.tar.gz
set -eu
cd "$(dirname "$0")/.."
JSON=$(realpath "${1:?Chemin du fichier contenu.json}")
ARCHIVE=$(realpath "${2:?Chemin de l'archive medias.tar.gz}")

if [ "${CONFIRMER:-}" != "OUI" ]; then
  printf "La base du site sera vidée puis remplie avec %s. Taper OUI pour continuer : " "$JSON"
  read -r REPONSE
  [ "$REPONSE" = "OUI" ] || { echo "Abandon, rien n'a été modifié."; exit 1; }
fi

echo "1/3 Import des pages, images, réglages et comptes"
docker compose run --rm -T -v "$JSON":/tmp/contenu.json:ro app sh -c \
  "python manage.py migrate --noinput && python manage.py flush --noinput && python manage.py loaddata /tmp/contenu.json \
   && python manage.py fixtree && python manage.py update_index && python manage.py rebuild_references_index"

echo "2/3 Import des médias"
docker compose run --rm -T --no-deps --user 0 -v "$ARCHIVE":/tmp/medias.tar.gz:ro app sh -c \
  "tar -xzf /tmp/medias.tar.gz -C /app && chown -R sogeb:sogeb /app/media"

echo "3/3 Vidage du cache"
docker compose exec -T redis redis-cli FLUSHALL > /dev/null
echo "Import terminé."
