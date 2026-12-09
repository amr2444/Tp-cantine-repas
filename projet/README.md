# Prévision de la consommation électrique d'un bâtiment

Projet du module **Développement d'Applications Intelligentes**.

L'application prévoit la consommation électrique horaire d'un bâtiment pour les prochaines 24 heures, à partir de l'historique de consommation, du calendrier et de la météo.

## Équipe

| Membre | Rôle principal |
|---|---|
| El Bellaloui Amr | Données, modèle, prédiction, API, CI |
| Benlaama Issam | Exploration des données (notebooks), décisions d'architecture (ADR) |
| EL Younessi Soulaimane | Interface Streamlit, Docker |
| El Berrani Salaheddine | Tests (pytest), versionnement des données (DVC) |

## Structure du dépôt

```
prevision-consommation-electrique/
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example
├── docs/
│   ├── etude-de-conception.md
│   └── adr/
├── data/            (jamais dans Git, versionné avec DVC)
├── notebooks/       (exploration uniquement)
├── monprojet/       (package Python)
│   ├── config.py
│   ├── data.py
│   ├── train.py
│   ├── predict.py
│   └── api/
├── ui/              (Streamlit)
├── tests/           (pytest)
├── models/          (produit par l'entraînement, jamais dans Git)
└── Dockerfile, docker-compose.yml
```

## Données

Bâtiment **Hog_office_Betsy** (bureaux, ~23 000 m², fuseau US/Central) du jeu de données public
[Building Data Genome Project 2](https://github.com/buds-lab/building-data-genome-project-2) :
consommation électrique horaire sur 2016–2017 et température extérieure du site.

## Installation

Python 3.11 à 3.13. Depuis la racine du dépôt (PowerShell) :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell refuse d'activer l'environnement : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis relancer l'activation.

## Commandes

Dans l'ordre, environnement activé :

```powershell
python -m monprojet.data            # télécharge les données (≈195 Mo, une seule fois) et crée data/batiment.csv
python -m monprojet.train           # choisit le modèle sur la validation, le mesure sur le test, le sauvegarde s'il bat la baseline de 10 %
python -m monprojet.predict 2017-08-15   # la prévision heure par heure d'un jour, dans le terminal
python -m pytest                    # les tests (n'ont pas besoin des vraies données)
ruff check monprojet tests ui       # le style
```

## L'API

```powershell
copy .env.example .env              # puis choisir une vraie clé dans API_KEY
uvicorn monprojet.api.main:app --reload --env-file .env
```

Documentation interactive : http://localhost:8000/docs

| Route | Rôle |
|---|---|
| `GET /health` | public : modèle chargé ? dates prévisibles ? |
| `POST /v1/prevision` | `{"date": "2017-08-15"}` + en-tête `X-API-Key` → les 24 heures prévues, la consommation réelle et la baseline |

Codes d'erreur : 401 (clé), 422 (date invalide), 404 (date hors des données), 503 (pas de modèle). Voir `docs/adr/003-api-et-securite.md`.

## L'interface

```powershell
python -m streamlit run ui/app.py   # l'API doit tourner ; http://localhost:8501
```

Choisir un jour, saisir la clé, cliquer sur « Prévoir » : la courbe prévue, la consommation réelle et la baseline, le total et le pic du jour.

## Docker

```powershell
docker compose up -d --build        # l'API (8000) et l'interface (8501) ; data/ et models/ montés en lecture seule
docker compose down
```

L'image ne contient ni les données, ni le modèle, ni la clé : ils arrivent au lancement.

## Versionner les données avec DVC

```powershell
dvc init
dvc add data/batiment.csv           # crée data/batiment.csv.dvc, versionné par Git
git add data/batiment.csv.dvc data/.gitignore .dvc
git commit -m "Données : Hog_office_Betsy 2016-2017"
mkdir $env:USERPROFILE\dvc-stockage
dvc remote add --local -d stockage $env:USERPROFILE\dvc-stockage
dvc push                            # un coéquipier fera : git pull puis dvc pull
```

## Intégration continue

`.github/workflows/projet.yml`, à la racine du dépôt (GitHub ne lit pas ailleurs) : à chaque push et pull request qui touche `projet/`, `ruff`, `pytest` puis `docker build`. Les tests fabriquent un faux bâtiment : la CI ne télécharge pas les 195 Mo.

## Décisions d'architecture

| ADR | Décision |
|---|---|
| `docs/adr/001-seuil.md` | le modèle doit battre la baseline « J-7 » d'au moins 10 % de MAE |
| `docs/adr/002-validation.md` | découpage chronologique 2016 / S1 2017 / S2 2017, variables d'au moins 24 h |
| `docs/adr/003-api-et-securite.md` | une date en entrée, clé dans `X-API-Key`, codes d'erreur |
