# Site web institutionnel de la SOGEB

Site de la Société de Gestion et d'Exploitation du Backbone National (SOGEB S.A), construit avec
**Wagtail 7.4 LTS** (Django 5.2 LTS, Python). Voir aussi `06_Conception_technique/` dans le dossier du projet.

## Démarrer sur un poste de développement (Windows)

Prérequis : [Python 3.12](https://www.python.org/downloads/) (cocher « Add python.exe to PATH » à l'installation).

```powershell
cd sogeb-site
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py initialiser_sogeb
python manage.py createsuperuser
python manage.py runserver
```

- Site : http://localhost:8000
- Administration : http://localhost:8000/gestion/

En développement, la base est un simple fichier `db.sqlite3` et les courriels s'affichent dans le terminal.
Pour repartir de zéro : supprimer `db.sqlite3` et le dossier `media/`, puis relancer `migrate` et `initialiser_sogeb`.

Sous Linux ou macOS, remplacer `.venv\Scripts\activate` par `source .venv/bin/activate`.

## Lancer les tests

```powershell
python manage.py test apps
```

Les tests vérifient que les pages s'affichent, que les brouillons restent invisibles, qu'il n'y a qu'un titre H1 par
page, que le formulaire de contact fonctionne et bloque les robots, les droits de chaque rôle, la double
authentification, le journal des incidents et les contrôles de l'état du site.

## Organisation du code

| Dossier | Contenu |
|---|---|
| `sogeb/settings/` | Réglages : `base.py` (communs), `dev.py` (poste), `production.py` (recette et production) |
| `apps/core/` | Paramètres du site (coordonnées, réseaux sociaux), chiffres clés, valeurs, blocs de contenu, commande `initialiser_sogeb`, tests |
| `apps/home/` | Page d'accueil |
| `apps/pages/` | Pages institutionnelles (La SOGEB, mentions légales) et pages infrastructure (Backbone, Data center) |
| `apps/services/` | Liste des services et fiches service |
| `apps/actualites/` | Liste des actualités et articles (catégories : Actualité, Communiqué, Vie de l'entreprise) |
| `apps/medias/` | Documents et médias |
| `apps/contact/` | Page contact et formulaire (avec champ anti-robot) |
| `apps/supervision/` | Tableau de bord de l'administration, page « État du site », journal des incidents, adresse `/sante/` |
| `templates/` | Gabarits HTML : `base.html`, morceaux réutilisés (`includes/`), affichage des blocs (`blocks/`) |
| `static/` | Feuille de style aux couleurs de la charte, polices Montserrat et Barlow Condensed, logo, scripts du menu mobile et des animations |
| `docker/` | Configuration Nginx (HTTPS, en-têtes de sécurité) et emplacement des certificats |
| `scripts/` | `sauvegarde.sh` (base + médias, 30 jours), `deployer.sh` (mise à jour), `generer_carte_guinee.py` (carte), `rendus/` (images d'attente : fibre, data center) |

### Ajouter un champ à un type de page

1. Ajouter le champ dans le `models.py` concerné et dans `content_panels`.
2. `python manage.py makemigrations` puis `python manage.py migrate`.
3. Afficher le champ dans le gabarit correspondant (`templates/<application>/<type>.html`).

## Rôles et accès

Les rôles sont créés par `initialiser_sogeb` et remis à jour à chaque `completer_sogeb` (donc à chaque lancement de
`LANCER_LE_SITE.bat` et à chaque `scripts/deployer.sh`). Code : `apps/core/roles.py`.

| Groupe | Pour qui | Droits |
|---|---|---|
| **Communication – Publication** | Direction marketing et communication | Rédiger, publier, images, documents, coordonnées, chiffres clés, valeurs, redirections |
| **Communication – Rédaction** | Contributeurs occasionnels | Rédiger et ajouter des images ; soumettre à validation sans publier |
| **DSSI – Administration technique** | DSSI | Tout le contenu, plus : comptes et rôles, sites, circuits de validation, **État du site** |
| Superutilisateur | 1 ou 2 personnes | Tout. Réservé à la maintenance |

Circuit « Validation communication » : ce que soumet un rédacteur est relu par la communication ou la DSSI.

Créer un accès : **Paramètres › Utilisateurs › Ajouter un utilisateur**, onglet **Rôles**, cocher un seul groupe.
L'aide pas à pas est aussi sur la page d'accueil de l'administration (panneau « Aide rapide »).

### Double authentification

Obligatoire pour tous les comptes de l'administration : à la première connexion, chaque personne scanne un code QR
avec une application (Google Authenticator, Microsoft Authenticator…), puis saisit un code à 6 chiffres à chaque
connexion. Téléphone perdu : la DSSI supprime l'appareil de la personne (**Paramètres › Utilisateurs**, menu « ⋯ »
› 2FA). Pour un essai local seulement, on peut la couper avec la variable `SOGEB_2FA=0`.

## Tableau de bord et état du site

- **Accueil de l'administration** : grandes tuiles pour les actions courantes (publier une actualité, ajouter des
  photos, modifier l'accueil, lire les messages, coordonnées, comptes), résumé de l'état du site pour la DSSI,
  aide rapide.
- **Menu « État du site »** (DSSI et superutilisateurs) : sécurité (débogage, clé secrète, HTTPS, contrôle Django,
  double authentification, comptes inutilisés, tentatives de connexion), mises à jour (fin de support de Django et
  Wagtail, **vulnérabilités connues** des bibliothèques installées, d'après pypi.org), base de données (connexion,
  temps de réponse, taille, migrations), cache, espace disque, fraîcheur des sauvegardes, formulaire de contact.
- **Journal des incidents** : erreurs serveur, pages lentes (plus de 2 s), alertes de sécurité et blocages de compte,
  regroupés et marquables comme résolus. Les visiteurs ne voient qu'une page d'erreur simple.
- **Comptes bloqués** (5 erreurs de mot de passe) : déblocage en un clic.
- `python manage.py etat_du_site` affiche le même bilan dans un terminal (code de sortie 1 ou 2 si problème) ;
  l'adresse publique `/sante/` répond 200 ou 503 pour un outil de surveillance (Uptime Kuma, Zabbix…).

## Tenue de charge

- Nginx garde chaque page publique 30 secondes (micro-cache) : un pic de visites ne sollicite presque pas
  l'application. Les personnes connectées voient toujours la version à jour. Si l'application tombe, Nginx continue
  de servir la dernière version connue des pages, sinon une page de maintenance.
- Gunicorn (plusieurs processus × 4 fils), Redis pour le cache et les sessions, PostgreSQL réglé et isolé sur un
  réseau interne sans accès extérieur. L'application est redémarrée automatiquement si `/sante/` ne répond plus.
- Limites par adresse IP larges (beaucoup d'abonnés mobiles partagent une même adresse) ; formulaire de contact et
  connexion limités plus strictement.

## Mise en production (serveur Linux au data center, avec la DSSI)

Prérequis : Docker et Docker Compose, ports 80 et 443 ouverts, nom de domaine pointant vers le serveur.

```bash
git clone <dépôt> /opt/sogeb-site && cd /opt/sogeb-site
cp .env.example .env            # puis remplir toutes les valeurs
# Copier le certificat dans docker/certs/fullchain.pem et docker/certs/privkey.pem
docker compose up -d --build
docker compose run --rm app python manage.py migrate
docker compose run --rm app python manage.py initialiser_sogeb   # première installation uniquement
docker compose run --rm app python manage.py createsuperuser
```

Dans l'administration, **Paramètres → Sites** : remplacer `localhost` par le nom de domaine officiel.

Mises à jour ensuite : `./scripts/deployer.sh` (récupère le code, sauvegarde, reconstruit, migre, redémarre).

Sauvegarde nocturne, à ajouter dans la crontab du serveur :

```
30 2 * * * cd /opt/sogeb-site && ./scripts/sauvegarde.sh >> backups/sauvegarde.log 2>&1
```

## Sécurité et montée en charge

- **Charge** : Gunicorn lance plusieurs processus avec 4 fils chacun (`gunicorn.conf.py`, réglable par `GUNICORN_WORKERS`
  et `GUNICORN_THREADS`). Redis garde en cache l'en-tête, le pied de page, les chiffres clés, les images redimensionnées
  et les sessions ; le cache est renouvelé automatiquement à chaque publication (`apps/core/cache.py`).
  PostgreSQL réutilise ses connexions. Sur le poste de développement, SQLite fonctionne en mode WAL pour accepter
  plusieurs personnes à la fois (lien de démonstration).
- **Administration** : blocage 1 h après 5 échecs de connexion (django-axes), mots de passe de 12 caractères minimum,
  déconnexion après 8 h, circuit de validation, adresse `/gestion/` non standard.
- **Formulaire de contact** : champ piège anti-robots, 5 messages au plus par adresse IP toutes les 10 minutes,
  limite de débit dans Nginx.
- **Secrets** : aucune clé dans le code. En production, `DJANGO_SECRET_KEY` vient du `.env` ; sur un poste de
  développement, une clé propre au poste est créée dans `.cle_secrete_locale` (non versionné).
- **Chiffres et coordonnées officiels** : `apps/core/contenu_officiel.py`. La commande `completer_sogeb` (lancée à
  chaque démarrage et déploiement) remplace les anciennes valeurs encore présentes en base.

## Avant la mise en ligne

- [ ] Coordonnées officielles saisies dans **Paramètres → Paramètres du site**
- [x] Chiffres officiels confirmés : 4 365 km de fibre optique, 10 régions, 44 préfectures (novembre 2026)
- [ ] Adresse destinataire du formulaire renseignée sur la page Contact
- [ ] Photographies réelles ajoutées (bannière d'accueil, pages Backbone et Data center)
- [ ] Mentions légales et politique de confidentialité complétées puis publiées
- [ ] Page Documents et médias publiée si des contenus validés existent
- [ ] Comptes nominatifs créés
- [ ] Chaque compte a activé sa double authentification
- [ ] Menu « État du site » : aucun point « À corriger »
- [ ] Outil de surveillance de la DSSI branché sur `https://<domaine>/sante/`
- [ ] Redirections des anciennes adresses WordPress (**Paramètres → Redirections**)
- [ ] Test de restauration d'une sauvegarde
