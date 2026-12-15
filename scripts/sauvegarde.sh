#!/bin/sh
# Sauvegarde de la base et des médias, puis copie vers le serveur de secours (planifiée chaque nuit avec cron).
# Ligne cron : 30 2 * * * cd /chemin/du/projet && ./scripts/sauvegarde.sh >> backups/sauvegarde.log 2>&1
# Restauration : scripts/restaurer.sh (voir docs/EXPLOITATION.md).
set -eu
cd "$(dirname "$0")/.."
DOSSIER="${DOSSIER_SAUVEGARDE:-./backups}"
DATE=$(date +%Y-%m-%d_%H%M)
# Les sauvegardes contiennent les comptes de l'administration : lisibles par le seul compte du serveur
umask 077
mkdir -p "$DOSSIER"

docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$DOSSIER/base_$DATE.dump"
# Contrôle : une sauvegarde vide ou illisible arrête le script (et n'écrase rien sur le serveur de secours)
docker compose exec -T db pg_restore --list < "$DOSSIER/base_$DATE.dump" > /dev/null
docker compose run --rm -T --no-deps --user "$(id -u):$(id -g)" -v "$(realpath "$DOSSIER")":/sauvegarde app \
  tar -czf "/sauvegarde/medias_$DATE.tar.gz" -C /app media

# Conservation sur ce serveur : 30 jours
find "$DOSSIER" -name 'base_*.dump' -mtime +30 -delete
find "$DOSSIER" -name 'medias_*.tar.gz' -mtime +30 -delete

# Copie vers le serveur de secours (SAUVEGARDE_DISTANTE dans .env, clé SSH ~/.ssh/sauvegarde_secours)
DISTANT=$(sed -n 's/^SAUVEGARDE_DISTANTE=//p' .env 2>/dev/null | tr -d "\"'" | tail -n 1)
if [ -n "$DISTANT" ]; then
  rsync -a --timeout=600 -e "ssh -i $HOME/.ssh/sauvegarde_secours -o BatchMode=yes" \
    "$DOSSIER/base_$DATE.dump" "$DOSSIER/medias_$DATE.tar.gz" "$DISTANT"
  echo "Copie vers le serveur de secours terminée"
fi
echo "Sauvegarde terminée : $DATE"
