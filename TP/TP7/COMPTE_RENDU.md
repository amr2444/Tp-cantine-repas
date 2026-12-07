# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la racine du dépôt `Tp-cantine-repas`, et non dans `TP/TP7`. Ses commandes s'exécutent dans `TP/TP7` grâce à `working-directory`.

Dernière ligne de `python -m pytest` après la mise en place :

```
[À COLLER — attendu : 8 failed, 42 passed]
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
# Intégration continue de MaintAI (TP7).
# GitHub ne lit ce fichier qu'à la racine du dépôt : .github/workflows/ci.yml
# À chaque push sur main et à chaque pull request : lint, entraînement, tests, image Docker.
# À chaque tag v* (v0.5.0, v0.5.1...) : l'image est en plus publiée sur ghcr.io.

name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP/TP7          # le projet est dans ce dossier du dépôt

jobs:
  test:
    runs-on: ubuntu-latest             # une machine Linux neuve, prêtée par GitHub
    steps:
      - uses: actions/checkout@v5      # 1. récupérer le code du commit
      - uses: actions/setup-python@v6  # 2. installer Python, comme sur nos PC
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/TP7/requirements.txt
      - run: pip install -r requirements.txt   # 3. les bibliothèques (versions figées), puis le package
      - run: pip install -e .
      - run: ruff check maintai tests ui       # 4. le style et les erreurs simples
      - run: python -m maintai.dataset         # 5. les données, puis le modèle
      - run: python -m maintai.train
      - run: python -m pytest                  # 6. les tests : un seul échec et le run est rouge
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            TP/TP7/models/
            TP/TP7/data/sensors.csv

  image:
    needs: test                        # seulement si le job test est vert
    runs-on: ubuntu-latest
    permissions:
      contents: read                   # lire le code du dépôt
      packages: write                  # publier l'image sur ghcr.io
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')   # seulement pour un tag v0.5.0, v0.5.1...
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | [À COMPLÉTER] |
| durée | [À COMPLÉTER — quelques minutes] |
| étape en échec | `python -m pytest` (job `test`) |
| étapes et job « skipped » | l'envoi de l'artefact `maintai-modele` (après l'étape rouge), et tout le job `image` (`needs: test`) |
| tests en échec (journal de l'étape rouge) | les 5 tests de `tests/test_monitoring.py` : journal des requêtes vide, `/stats` qui ne compte rien, aucune ligne dans `predictions.jsonl`, `mean_shift` qui renvoie toujours 0 |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

Rien : aucun run ne démarre, et l'onglet propose de créer un premier workflow. GitHub ne lit les workflows qu'à un seul endroit, `.github/workflows/` **à la racine** du dépôt. Un fichier ailleurs est un simple fichier texte. Localement, `test_ci.py` le détecte (10 failed et un message qui demande de déplacer le dossier).

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Un run rouge prouve que le code ne s'installe pas, ne respecte pas le style ou casse un test, sur une machine neuve qui n'a rien de notre PC. Le fusionner casserait `main` pour toute l'équipe, et le prochain tag publierait une image défectueuse. La règle « on ne fusionne que du vert » garantit que `main` passe toujours les tests.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
[À COLLER — de la forme :
api-1  | 2026-12-… INFO GET /health 200 0.8 ms
api-1  | 2026-12-… INFO POST /v1/predict 200 3.1 ms
api-1  | 2026-12-… INFO POST /v1/predict 401 0.6 ms]
```

Réponse de `GET /stats` après vos essais :

```
[À COLLER — de la forme {"requests":10X,"errors":0,"mean_latency_ms":…,"by_status":{"200":10X}}]
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | `temperature_c` écart ≈ 0,02, ok (les quatre variables ok) [À VÉRIFIER] | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | `temperature_c` écart ≈ 0,76, **DÉRIVE** ; les trois autres ok [À VÉRIFIER] | 1 |

Le run de la pull request après le sprint 2 : lien, durée, résultat.

[À COMPLÉTER] — vert : les deux jobs `test` et `image` réussissent ; l'étape « Publier l'image » est sautée (ce n'est pas un tag).

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/amr2444/maintai:v0.5.0
```
[À VÉRIFIER : le compte est en minuscules]

Sur le PC de déploiement (prénom du membre : [À COMPLÉTER]), sortie de `docker compose ps` :

```
[À COLLER]
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://<IP>:8000/health` | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit | `http://<IP>:8501` | la page MaintAI, URL de l'API `http://api:8000` dans la barre latérale |
| `simulate --url ... --hotter 15` | `http://<IP>:8000` | « 50 relevés envoyés à http://<IP>:8000 : N alertes » [À COMPLÉTER] |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
[À COLLER — attendu : temperature_c écart ≈ 1,48 DÉRIVE]
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

La dérive compare la **moyenne de tout le journal** à celle de l'entraînement. Au sprint 2, le journal contenait 50 relevés normaux puis 50 relevés à +15 °C : la moyenne n'était décalée que d'environ 7,5 °C, soit ≈ 0,76 écart-type. Sur le PC de déploiement, le journal est neuf et ne contient que les 50 relevés chauds : la moyenne est décalée de 15 °C, soit ≈ 1,5 écart-type. Les relevés normaux anciens diluent la dérive : il faudrait ne comparer que les relevés récents (fenêtre glissante, exercice 3).

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/amr2444/maintai:v0.5.0` | 0.5.0 | — |
| version 2 | `ghcr.io/amr2444/maintai:v0.5.1` | 0.5.1 | [À COMPLÉTER — téléchargement + démarrage, de l'ordre de la minute] |
| retour arrière | `ghcr.io/amr2444/maintai:v0.5.0` | 0.5.0 | [À COMPLÉTER — quelques secondes : l'image est déjà sur le PC] |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut Docker Desktop, le dossier `deploy` (`compose.yaml`), un `.env` écrit à la main (`MAINTAI_IMAGE`, la clé, les origines) et l'artefact du run (`models/` et `data/`). Il n'y a **ni Python, ni `.venv`, ni le code source, ni Git** : tout cela est dans l'image téléchargée depuis ghcr.io.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

Une page au plus. Complétez le tableau avec la démonstration et vos lectures.

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | nos PC + les machines de GitHub (CI) + un PC avec Docker | un cluster Kubernetes (sur site ou dans le cloud) | le cloud Microsoft Azure (espace de travail Azure ML) |
| Ce qu'il faut installer ou payer | outils libres et gratuits ; GitHub Actions gratuit pour un dépôt public ou un petit volume | gratuit (libre), mais un cluster Kubernetes à installer, payer et administrer : compétences rares | abonnement Azure, facturation à l'usage (calcul, stockage, points de terminaison) |
| Suivi des expériences | MLflow (`mlflow.db` local, `mlflow ui`) ; DVC pour les données | Kubeflow Pipelines garde chaque exécution ; souvent couplé à MLflow | intégré (« jobs », métriques, modèles enregistrés), compatible MLflow |
| Pipeline d'entraînement planifié | à la main (`python -m maintai.train`) ; possible avec un workflow Actions planifié (`schedule:`) | oui : pipelines en étapes conteneurisées, planifiables, exécutées sur le cluster | oui : pipelines et planifications intégrés, calcul à la demande |
| Mise en service du modèle | image Docker publiée sur ghcr.io, `docker compose up` sur un PC, version choisie dans `.env` | KServe : mise à l'échelle automatique, déploiements progressifs | points de terminaison gérés (en ligne ou par lots), mise à l'échelle par Azure |
| Surveillance | journal, `/stats`, `drift.py` écrits par nous, lancés à la main | à ajouter (Prometheus, Grafana…) | surveillance de modèle et de dérive intégrée, alertes Azure Monitor |
| Quand ça vaut la complexité | un modèle, une petite équipe, un site, peu de trafic : c'est notre cas | beaucoup de modèles et d'équipes, une infrastructure Kubernetes déjà en place | une entreprise déjà sur Azure, qui préfère payer un service géré plutôt qu'administrer |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

**Notre chaîne actuelle.** Un seul modèle léger, une seule usine, une petite équipe : MLflow, DVC, Docker et GitHub Actions couvrent tout le besoin, sans coût ni administration de cluster, et chaque pièce reste compréhensible. Nous changerions d'avis si MaintAI devait servir plusieurs usines avec un modèle par type de machine, être réentraîné automatiquement chaque semaine, et garantir une disponibilité forte. Azure ML si l'entreprise est déjà cliente de Microsoft et n'a pas d'équipe Kubernetes ; Kubeflow si elle a déjà un cluster et des compétences en interne.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

L'image est construite et publiée sur ghcr.io par la CI, seulement pour un tag `v*` après des tests verts ; le PC de déploiement la télécharge avec `docker compose up`, et reçoit le modèle et les données (l'artefact du même run) par des volumes. La version en service est une ligne de `.env` (`MAINTAI_IMAGE`) : revenir en arrière, c'est remettre l'ancien tag et relancer `docker compose up -d`.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, à chaque push et pull request, que le projet s'installe avec les versions figées, respecte le style (ruff), produit des données et un modèle, passe tous les tests et donne une image Docker qui se construit. Elle ne vérifie **pas** que l'image tourne vraiment (aucun conteneur lancé), que le modèle est bon sur des données réelles, que le déploiement fonctionne sur le PC cible (réseau, pare-feu, `.env`, volume du modèle), ni que les données reçues en production ressemblent à celles de l'entraînement.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Un tag est une décision humaine : « cette version est prête ». Il donne un nom stable et lisible (`v0.5.0`) qu'on peut déployer, citer et remettre en service. Publier à chaque push remplirait le registre d'images intermédiaires sans nom clair, et rendrait le retour arrière flou.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   De `secrets.GITHUB_TOKEN` : un jeton temporaire que GitHub crée automatiquement pour chaque run, valable seulement pendant le run, avec les droits déclarés dans `permissions:` (`packages: write`). Il n'est jamais écrit dans un fichier ni affiché dans le journal (GitHub le masque).
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le troisième : **la surveillance du modèle** (le journal des prédictions et `python -m maintai.drift`). `/health` dit seulement que le service répond, et `/stats` que les requêtes se passent bien (200, durée normale). Seule la comparaison des entrées reçues aux données d'entraînement (ou, mieux, des prédictions aux pannes réellement constatées) montre que le modèle ne correspond plus à la réalité.

## 8. Le rendu Git

- Lien de la pull request : [À COMPLÉTER]
- La CI est verte sur la pull request : [oui / non]
- Le tag `tp7` existe sur GitHub : [oui / non]
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non

## 9. Ce qui reste flou

[À COMPLÉTER]
