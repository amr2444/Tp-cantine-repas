# ADR 006 : Déploiement de MaintAI et retour arrière

Date : 07/12/2026 · Auteurs : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]

## Contexte
Le chef de projet veut que la version en service soit une version testée, et qu'on puisse la remplacer par la précédente en une minute. La machine de déploiement n'a ni Python ni le code source : seulement Docker. Il faut décider comment l'image et le modèle y arrivent, et comment on revient en arrière.

## Options étudiées

### Comment l'image arrive sur le PC de déploiement
1. **Construire sur place** (`git clone`, puis `docker build`) : pas de registre à gérer. Mais il faut Git et le code sur la machine, chaque build peut donner un résultat différent (bibliothèques téléchargées le jour même), et rien ne garantit que ce code a passé les tests.
2. **Copier l'image à la main** (`docker save` / `docker load`, clé USB) : fonctionne hors ligne, mais rien n'est tracé, le fichier pèse plus d'1 Go, et on ne sait plus quelle version tourne.
3. **Télécharger l'image publiée par la CI sur ghcr.io** (tag `v*`) : l'image est construite une seule fois, après des tests verts, et porte un nom de version stable (`ghcr.io/amr2444/maintai:v0.5.0`). Il faut une connexion à Internet et un paquet public (ou une connexion au registre).

### Comment le modèle arrive
1. **Dans l'image** : une seule chose à télécharger, mais chaque nouveau modèle demande une nouvelle image (rejeté par l'ADR 005).
2. **L'artefact `maintai-modele` du même run CI**, dézippé à côté de `compose.yaml` et monté en lecture seule : le modèle et l'image viennent du même commit testé. Il faut le télécharger à la main depuis la page du run.

### Comment revenir en arrière
1. **Reconstruire l'ancienne version** depuis Git : lent (build complet), et la nouvelle image remplace l'ancienne.
2. **Changer le tag d'image** dans `.env` (`MAINTAI_IMAGE=...:v0.5.0`), puis `docker compose up -d` : l'ancienne image est encore dans le registre (souvent même sur le PC). Docker recrée les conteneurs en quelques secondes.

## Décision
**L'image est téléchargée depuis ghcr.io, publiée par la CI seulement pour un tag `v*` après des tests verts ; le modèle et les données viennent de l'artefact du même run, montés par volume ; la version en service est la ligne `MAINTAI_IMAGE` de `.env`.** Pour revenir en arrière, on remet l'ancien tag dans `.env` et on relance `docker compose up -d`.

Raison principale : la version en service est forcément une version testée et nommée, et le retour arrière se fait en changeant une seule ligne, sans build et sans code source.

## Conséquences
- **Facilité** : déploiement en trois fichiers (`compose.yaml`, `.env`, l'artefact) sur une machine sans Python. Retour arrière en moins d'une minute. `/docs` et le titre de l'API affichent la version en service. `restart: unless-stopped` relance les conteneurs après un plantage ou un redémarrage.
- **Ce que ce choix coûte** : le paquet ghcr.io doit être public (ou chaque machine doit s'y connecter). L'artefact du modèle se télécharge à la main et expire au bout de 90 jours sur GitHub. Le `.env` de production est écrit à la main, hors de Git, donc sans historique. Revenir à l'ancienne image ne remet pas l'ancien modèle : si le modèle a changé avec la version, il faut aussi remettre l'ancien dossier `models/`.
- **À surveiller** : `/health` (`model_loaded: true`) après chaque déploiement ; `docker compose logs api` et `/stats` (erreurs 5xx, durée) ; `python -m maintai.drift` dans le conteneur ; garder les anciens tags dans le registre et l'ancien dossier `models/` tant que la nouvelle version n'est pas validée.
