# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP6.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```
Hello from Docker!
This message shows that your installation appears to be working correctly.
```

Dernière ligne de `python -m pytest` après la mise en place :

```
5 failed, 33 passed
```

(Résultat indiqué par le polycopié pour le starter : nous avons copié le starter déjà complété.)

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   L'**image** est le résultat figé et nommé de la recette (`maintai:0.4.0`) : système, Python, bibliothèques et code. Elle ne tourne pas. Le **conteneur** est une copie de l'image qui tourne, isolée (ses propres fichiers, son réseau, ses processus). Une même image peut lancer autant de conteneurs qu'on veut, comme un plan de carte et les cartes fabriquées.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Chaque instruction crée une couche, et Docker réutilise toutes les couches jusqu'à la première qui change. Les bibliothèques sont lentes à installer et changent rarement ; le code change souvent. En copiant d'abord la liste seule, puis en installant, une modification du code ne refait que les deux dernières couches : le `pip install` reste en cache.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   Le modèle monté dans le conteneur a été écrit par scikit-learn 1.8.0 ; il doit être relu par la même version (le `InconsistentVersionWarning` du TP4). Une image est un environnement fini, pas une bibliothèque à installer à côté d'autres : on fige tout avec `==` pour qu'elle soit identique à chaque build.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   L'image **sert** des prédictions : on n'y entraîne pas (MLflow), on n'y versionne pas de données (DVC), on n'y lance pas de tests (pytest). Ces outils grossiraient l'image, ralentiraient le build et ajouteraient des failles possibles, sans rien apporter au service.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

# 1. Image de départ : Linux + Python 3.11 (la même version que sur nos PC), en version légère
FROM python:3.11-slim

# 2. Dossier de travail dans l'image
WORKDIR /app

# 3. Les bibliothèques AVANT le code : cette étape lente reste en cache tant que la liste ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# 4. Le code, qui change souvent : en dernier
COPY maintai ./maintai
COPY ui ./ui

# 5. Où chercher le modèle et les données : des dossiers montés au lancement (volumes), pas dans l'image
ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv

# 6. Le port de l'API ; 0.0.0.0 = toutes les interfaces (127.0.0.1 serait injoignable depuis le PC)
EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Build | Durée | Taille de l'image (`docker images`) |
|---|---|---|
| premier build | quelques minutes (étape `RUN pip install`) | 1,13 Go (contenu : 260 Mo) |
| build suivant (`docker compose up --build`) | 5,7 s | identique |

Que signifie `CACHED` dans le journal du second build ?

Docker a reconnu que l'instruction et ses fichiers d'entrée n'avaient pas changé : il réutilise la couche du build précédent au lieu de la refaire. `FROM`, `WORKDIR`, `COPY requirements-docker.txt` et surtout `RUN pip install` sont `CACHED` ; seuls `COPY maintai` (le code a changé) et les instructions suivantes sont refaits.

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` :

```
docker run -d --name maintai-api -p 8000:8000 --env-file .env -v "%cd%\models:/app/models:ro" maintai:0.4.0
```

| Essai | Réponse |
|---|---|
| `GET /health` | 200 : `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict` sans clé | 401 : `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict` avec la clé | 200 : `{"failure_probability": 0.9553, "alert": true, "threshold": 0.2, "model_version": "2026-12-07T11:38:42Z"}` |

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

Observé : `/health` répond `{"status":"ok","model_loaded":false}`, et `/v1/predict` (avec la clé) répond **503** « Modèle non chargé ». L'image ne contient pas le modèle (`models/` est dans `.dockerignore`) : sans volume, `/app/models` est vide dans le conteneur. L'API démarre quand même (décision de l'ADR 002) et le signale.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

Les journaux disent « Uvicorn running on http://127.0.0.1:8000 » : tout semble normal. Pourtant, `http://localhost:8002/health` ne répond pas : le navigateur affiche « Cette page ne fonctionne pas · localhost n'a envoyé aucune donnée · ERR_EMPTY_RESPONSE ». Dans un conteneur, `127.0.0.1` désigne **le conteneur lui-même** : uvicorn n'accepte que les requêtes nées à l'intérieur. Les requêtes du PC arrivent par l'interface réseau que Docker relie au port publié, et personne n'y écoute. `0.0.0.0` (toutes les interfaces) est nécessaire.

## 5. Sprint 2 : Docker Compose

Votre `compose.yaml` :

```yaml
# MaintAI en deux conteneurs : l'API et l'interface Streamlit.
# Lancer : docker compose up --build      Arrêter : docker compose down

services:
  api:
    build: .
    image: maintai:0.4.0
    env_file: .env                     # MAINTAI_API_KEY, comme au TP2
    ports:
      - "8000:8000"                    # PC:conteneur
    volumes:
      - ./models:/app/models:ro        # le modèle entraîné sur le PC, en lecture seule

  ui:
    image: maintai:0.4.0               # la même image que l'API, avec une autre commande
    command: ["python", "-m", "streamlit", "run", "ui/app.py",
              "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      MAINTAI_API_URL: http://api:8000 # depuis ce conteneur, l'API se joint par le nom de son service
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro            # les données affichées dans l'onglet « Données »
    depends_on:
      - api
```

Sortie de `docker compose ps` :

```
NAME        IMAGE           COMMAND                  SERVICE   STATUS         PORTS
tp6-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       Up 2 seconds   0.0.0.0:8000->8000/tcp
tp6-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        Up 1 second    0.0.0.0:8501->8501/tcp
```

Dans l'interface lancée par Compose, la prédiction affiche « Probabilité de panne : 95 % » et « ALERTE : au-dessus du seuil 0.2 ».

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

`http://api:8000`. Elle vient de la variable d'environnement `MAINTAI_API_URL` définie dans `compose.yaml` pour le service `ui`, et lue par `os.getenv("MAINTAI_API_URL", "http://localhost:8000")` dans `ui/app.py`. Hors de Compose, la variable n'existe pas et la valeur par défaut reste `localhost`.

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
> docker compose exec ui python -c "import httpx; print(httpx.get('http://api:8000/health').text)"
{"status":"ok","model_loaded":true}

> docker compose exec ui python -c "import httpx; print(httpx.get('http://localhost:8000/health').text)"
...
httpx.ConnectError: [Errno 111] Connection refused
```

Dans le conteneur `ui`, `localhost` désigne le conteneur `ui` lui-même, où aucune API n'écoute sur le port 8000. Compose place les deux services sur un même réseau où chacun se joint **par son nom** : `api`. Dans le navigateur, `localhost` désigne le PC, où Docker a publié le port 8000 de l'API (`-p 8000:8000`).

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
38 passed
```

## 6. Décision : l'ADR 005

Dans `docs/adr/005-image-docker.md`. Résumez ici votre décision en deux phrases :

Le modèle n'est pas dans l'image : il arrive au lancement par un volume en lecture seule (`./models:/app/models:ro`), ce qui permet de changer de modèle sans reconstruire l'image et garde le lien avec MLflow et DVC. `.dockerignore` laisse dehors les données, le modèle, le secret `.env`, l'historique MLflow, le cache DVC, l'environnement `.venv` et les tests, pour une image légère, partageable et sans secret.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   Dans l'image (`docker build`) : Linux et Python 3.11 (`FROM`), les bibliothèques figées (`RUN pip install`), le code `maintai/` et `ui/` (`COPY`). Au lancement : le modèle (volume `-v ./models:/app/models:ro`), les données (volume `./data:/app/data:ro`), la clé API et les origines CORS (`--env-file .env` ou `env_file:`), l'URL de l'API pour l'interface (`environment:`).
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image se partage (registre, collègues, serveurs) et chacune de ses couches peut être inspectée : une clé copiée dedans serait lisible par tous ceux qui ont l'image, même effacée dans une couche suivante. Chaque environnement doit aussi avoir sa propre clé, changeable sans reconstruire l'image.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   L'**environnement d'exécution complet** : le système, la version exacte de Python et toutes les bibliothèques figées, prêts à tourner sur n'importe quel PC ou serveur qui a Docker, sans `.venv` ni installation de six minutes. La liste devient : l'image (code + environnement), le modèle (MLflow, monté par volume), les données (DVC) et la configuration (`.env`).

## 8. Le rendu Git

- Lien de la pull request : [À COMPLÉTER]
- Le tag `tp6` existe sur GitHub : [oui / non]
- `git status` avant le commit : `.env`, `models/` ou `data/*.csv` apparaissaient-ils ? non

## 9. Ce qui reste flou

[À COMPLÉTER]
