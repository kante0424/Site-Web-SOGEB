#!/bin/sh
# Certificat HTTPS du site (à lancer depuis le dossier du projet sur le serveur).
#
#   ./scripts/certificat.sh autosigne
#       Certificat provisoire auto-signé, pour tester en interne avant que le domaine pointe vers le serveur.
#       Le navigateur affiche un avertissement : c'est normal tant que Let's Encrypt n'a pas pris le relais.
#
#   ./scripts/certificat.sh obtenir adresse@courriel www.domaine.gn domaine.gn
#       Certificat Let's Encrypt. Conditions : le DNS des domaines pointe vers l'adresse publique du serveur
#       et les ports 80 et 443 sont ouverts depuis Internet. L'adresse sert aux avis d'expiration ;
#       « - » à la place de l'adresse : aucune adresse transmise (le renouvellement automatique suffit).
#
#   ./scripts/certificat.sh renouveler
#       Renouvelle le certificat s'il expire dans moins de 30 jours, puis recharge Nginx.
#       Planifié par cron deux fois par jour (voir docs/EXPLOITATION.md).
set -eu
cd "$(dirname "$0")/.."
CERTS=docker/certs
mkdir -p "$CERTS" docker/letsencrypt

recharger_nginx() {
  if docker compose ps --status running --services 2>/dev/null | grep -qx nginx; then
    docker compose exec -T nginx nginx -s reload
  fi
}

# Copie le certificat Let's Encrypt en vigueur vers docker/certs (lu par Nginx)
installer() {
  docker compose --profile certificat run --rm -T --entrypoint sh \
    -v "$(realpath "$CERTS")":/certs certbot -c '
      d=$(ls /etc/letsencrypt/live | grep -v README | head -n 1)
      [ -n "$d" ] || { echo "Aucun certificat Let'"'"'s Encrypt trouvé"; exit 1; }
      cp -L "/etc/letsencrypt/live/$d/fullchain.pem" /certs/fullchain.pem
      cp -L "/etc/letsencrypt/live/$d/privkey.pem" /certs/privkey.pem
      chown '"$(id -u):$(id -g)"' /certs/fullchain.pem /certs/privkey.pem
      chmod 600 /certs/privkey.pem'
  recharger_nginx
}

case "${1:-}" in
  autosigne)
    IP=$(hostname -I | awk '{print $1}')
    umask 077
    openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
      -keyout "$CERTS/privkey.pem" -out "$CERTS/fullchain.pem" \
      -subj "/CN=site-sogeb-provisoire" -addext "subjectAltName=IP:$IP,DNS:localhost" 2>/dev/null
    chmod 644 "$CERTS/fullchain.pem"
    recharger_nginx
    echo "Certificat provisoire installé pour https://$IP (valable un an)."
    ;;
  obtenir)
    shift
    COURRIEL="${1:?Indiquer une adresse électronique pour les avis d'expiration}"
    shift
    [ $# -ge 1 ] || { echo "Indiquer au moins un nom de domaine"; exit 1; }
    DOMAINES=""
    for d in "$@"; do DOMAINES="$DOMAINES -d $d"; done
    if [ "$COURRIEL" = "-" ]; then CONTACT="--register-unsafely-without-email"; else CONTACT="--email $COURRIEL"; fi
    # shellcheck disable=SC2086
    docker compose --profile certificat run --rm -T certbot certonly --webroot -w /var/www/certbot \
      $DOMAINES $CONTACT --agree-tos --no-eff-email --non-interactive
    installer
    echo "Certificat Let's Encrypt installé. Penser à planifier le renouvellement (docs/EXPLOITATION.md)."
    ;;
  renouveler)
    if ls docker/letsencrypt/live 2>/dev/null | grep -qv README; then
      docker compose --profile certificat run --rm -T certbot renew --webroot -w /var/www/certbot --quiet
      installer
      echo "$(date '+%Y-%m-%d %H:%M') renouvellement vérifié"
    else
      echo "Pas encore de certificat Let's Encrypt : rien à renouveler."
    fi
    ;;
  *)
    sed -n '2,18p' "$0"
    exit 1
    ;;
esac
