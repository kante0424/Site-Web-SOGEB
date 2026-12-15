#!/bin/sh
# Enregistre le compte SMTP du formulaire de contact dans .env. Le mot de passe se tape dans une invite masquée :
# il n'apparaît ni à l'écran, ni dans l'historique des commandes, ni ailleurs que dans .env.
# Usage (depuis le dossier du projet sur le serveur) : ./scripts/definir_smtp.sh
set -eu
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Lancer d'abord scripts/preparer_env.sh"; exit 1; }

printf "Adresse du compte SMTP (ex. smtp@sogeb.net.gn) : "
read -r SMTP_UTILISATEUR
trap 'stty echo' EXIT INT TERM
stty -echo
printf "Mot de passe du compte (rien ne s'affiche pendant la saisie) : "
read -r SMTP_MDP
stty echo
echo

case "$SMTP_MDP" in
  *"'"*) echo "Ce mot de passe contient une apostrophe, non prise en charge. Rien n'est modifié."; exit 1 ;;
  "") echo "Mot de passe vide : rien n'est modifié."; exit 1 ;;
esac

export SMTP_UTILISATEUR SMTP_MDP
python3 - <<'PY'
import os
u, p = os.environ["SMTP_UTILISATEUR"].strip(), os.environ["SMTP_MDP"]
valeurs = {
    "EMAIL_HOST_USER": u,
    # Entre apostrophes : Docker Compose lit la valeur telle quelle (caractères spéciaux compris)
    "EMAIL_HOST_PASSWORD": f"'{p}'",
    "DEFAULT_FROM_EMAIL": f'"Site web SOGEB <{u}>"',
}
lignes = open(".env", encoding="utf-8").read().splitlines()
vues = set()
for i, ligne in enumerate(lignes):
    cle = ligne.split("=", 1)[0]
    if cle in valeurs:
        lignes[i] = f"{cle}={valeurs[cle]}"
        vues.add(cle)
lignes += [f"{c}={v}" for c, v in valeurs.items() if c not in vues]
open(".env", "w", encoding="utf-8").write("\n".join(lignes) + "\n")
PY
chmod 600 .env
unset SMTP_MDP

if docker compose ps --status running --services 2>/dev/null | grep -qx app; then
  docker compose up -d app >/dev/null
  echo "Compte SMTP enregistré, application redémarrée avec les nouveaux réglages."
else
  echo "Compte SMTP enregistré."
fi
