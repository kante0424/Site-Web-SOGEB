#!/bin/sh
# Crée le fichier .env de production, avec une clé secrète et un mot de passe de base générés sur le serveur.
# À lancer une seule fois, depuis le dossier du projet sur le serveur :
#   ./scripts/preparer_env.sh "adresse-ip-interne,www.domaine.gn,domaine.gn"
# Le premier nom sert d'adresse de l'administration ; on peut le changer plus tard dans .env (WAGTAILADMIN_BASE_URL).
# Le compte SMTP s'enregistre ensuite avec scripts/definir_smtp.sh (saisie masquée).
set -eu
cd "$(dirname "$0")/.."

if [ -e .env ]; then
  echo "Le fichier .env existe déjà : rien n'est modifié."
  exit 1
fi
HOTES="${1:?Indiquer les noms d'hôte autorisés, séparés par des virgules}"
PREMIER=$(echo "$HOTES" | cut -d, -f1 | tr -d ' ')

# Dossier des sauvegardes créé ici, avant Docker (sinon il appartiendrait à root)
mkdir -p backups
umask 077
CLE=$(openssl rand -base64 60 | tr -d '\n/+=')
MDP_BASE=$(openssl rand -hex 24)

cat > .env <<EOF
# Fichier de secrets du site : lisible par le seul compte d'administration (chmod 600). Ne jamais le copier ailleurs.
DJANGO_SECRET_KEY=$CLE
DJANGO_ALLOWED_HOSTS=$HOTES
WAGTAILADMIN_BASE_URL=https://$PREMIER

POSTGRES_DB=sogeb
POSTGRES_USER=sogeb
POSTGRES_PASSWORD=$MDP_BASE
DATABASE_URL=postgres://sogeb:$MDP_BASE@db:5432/sogeb

# Messagerie du formulaire de contact : compte et mot de passe enregistrés par scripts/definir_smtp.sh
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=mail.sogeb.net.gn
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=

# Copie des sauvegardes nocturnes vers le serveur de secours (utilisateur@serveur:), vide = pas de copie
SAUVEGARDE_DISTANTE=
EOF
chmod 600 .env
echo "Fichier .env créé (droits 600). Étape suivante : ./scripts/definir_smtp.sh"
