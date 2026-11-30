"""Réglages de Gunicorn (serveur de l'application en recette et en production).

Chaque processus traite plusieurs visites en parallèle grâce à des fils d'exécution (threads). Avec les valeurs par
défaut, un serveur à 4 cœurs sert 9 processus x 4 fils = 36 requêtes simultanées, ce qui couvre largement plusieurs
centaines de visiteurs connectés en même temps (une page se génère en quelques dizaines de millisecondes, et
l'en-tête, le pied de page et les chiffres clés sont en cache). Les valeurs s'ajustent dans le fichier .env.
"""
import multiprocessing
import os

bind = "0.0.0.0:8000"
# Plafonné à 12 par défaut : 12 x 4 = 48 connexions à PostgreSQL au plus (limite par défaut : 100)
workers = int(os.environ.get("GUNICORN_WORKERS", min(multiprocessing.cpu_count() * 2 + 1, 12)))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", 4))
timeout = 60
graceful_timeout = 30
keepalive = 5
# Redémarre chaque processus après un certain nombre de requêtes : évite toute dérive de mémoire sur la durée
max_requests = 2000
max_requests_jitter = 200
accesslog = "-"
forwarded_allow_ips = "*"  # seul Nginx, sur le réseau Docker interne, peut joindre l'application
