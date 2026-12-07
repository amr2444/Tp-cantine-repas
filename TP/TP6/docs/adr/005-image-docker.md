# ADR 005 : Contenu de l'image Docker de MaintAI

Date : 07/12/2026 · Auteurs : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]

## Contexte
MaintAI doit tourner sur un serveur où personne ne prépare de `.venv`. Nous emballons l'API et l'interface dans une image Docker (`maintai:0.4.0`). Il faut décider ce qui entre dans cette image et ce qui arrive au lancement : en particulier le modèle, qui change à chaque entraînement sans que le code change (TP5), et la clé API, qui est un secret.

## Options étudiées

### Décision 1 : le modèle dans l'image, ou par un volume ?
1. **Le modèle copié dans l'image** (`COPY models ./models`)
   - Gagné : l'image se suffit à elle-même. Une seule chose à livrer, et le couple code + modèle est figé et toujours cohérent.
   - Perdu : chaque nouveau modèle oblige à reconstruire et redistribuer toute l'image (environ 1,1 Go). L'image grossit, et un modèle entraîné sur des données sensibles part avec chaque copie de l'image. Le lien avec le run MLflow devient implicite.
2. **Le modèle monté au lancement** (`-v ./models:/app/models:ro`)
   - Gagné : on change de modèle (un autre run MLflow, un autre seuil) sans reconstruire l'image ; la même image sert en test et en production avec des modèles différents ; lecture seule, donc le conteneur ne peut pas abîmer le modèle.
   - Perdu : il faut livrer deux choses et ne pas oublier le volume. Sans lui, `/health` répond `model_loaded: false` et `/v1/predict` 503 (piège 1). Il faut aussi vérifier que la version de scikit-learn de l'image correspond à celle qui a écrit le modèle.

### Décision 2 : ce que `.dockerignore` laisse dehors
1. **Tout copier** (pas de `.dockerignore`) : rien à maintenir, mais l'image embarque `.venv/` (des centaines de Mo, compilés pour Windows), les données, les modèles, `mlflow.db`, le cache DVC et surtout `.env` avec la vraie clé.
2. **Exclure ce qui est lourd, local ou secret** : `.venv/`, `data/`, `models/`, `.env`, `mlflow.db`, `mlruns/`, `.dvc/`, `tests/`, `.git/`, `dist/`, `build/`, `*.egg-info/`, caches Python. Il faut maintenir la liste, et un oubli ne se voit pas tout de suite (d'où les tests de `tests/test_docker.py`).

## Décision
**Le modèle arrive par un volume en lecture seule, et `.dockerignore` exclut tout ce qui est lourd, local ou secret.** L'image ne porte que le code (`maintai/`, `ui/`) et ses bibliothèques, figées avec `==` (dont `scikit-learn==1.8.0`, la version qui a écrit le modèle). La clé API arrive par `--env-file .env` (ou `env_file:` dans Compose).

Raison principale : en MLOps, le modèle et les données changent sans que le code change (TP5). Les mettre dans l'image lierait chaque réentraînement à un nouveau build. Un secret, enfin, ne doit jamais entrer dans une image qu'on partage.

## Conséquences
- **Facilité** : une image légère et partageable sans risque, reconstruite en quelques secondes quand seul le code change (cache des couches). Un modèle remplaçable sans rebuild, et Compose lance l'API et l'interface en une commande.
- **Plus difficile** : le déploiement demande trois éléments cohérents (l'image, le dossier `models/`, le fichier `.env`), et l'image seule ne fonctionne pas.
- **À surveiller** : que le volume du modèle soit bien monté (`/health` doit dire `model_loaded: true`) ; que la version de scikit-learn de `requirements-docker.txt` reste celle du modèle (`model_info.json`, `requirements.txt` du run MLflow) ; que `.env` reste dans `.dockerignore` et dans `.gitignore`.
