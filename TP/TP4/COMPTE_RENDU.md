# Compte rendu · TP4 : MaintAI devient un package Python

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

---

## 1. Mise en place (dans `TP/TP4`, avec son propre `.venv`)

```
2 failed, 25 passed
```

(Résultat indiqué par le polycopié pour le starter : nous avons copié le starter déjà complété, sans relancer pytest sur la version vide.)

Quels sont les deux tests qui échouent, et pourquoi ?

Les deux tests de `tests/test_package.py`. `test_installed_version_matches_the_code` échoue parce que `importlib.metadata.version("maintai")` ne trouve aucun package installé nommé `maintai` (`PackageNotFoundError`). `test_command_is_declared` échoue parce qu'aucune commande `maintai-predict` n'est déclarée : le code existe dans le dossier, mais il n'est pas encore installé.

## 2. Sprint 1 : `pyproject.toml` et `pip install -e .`

```toml
dependencies = [
    "numpy>=2.0",
    "pandas>=2.2",
    "scikit-learn>=1.5",
    "joblib>=1.4",
    "httpx>=0.27",
]

[project.scripts]
maintai-predict = "maintai.cli:main"
```

Pourquoi `pytest` et `fastapi` ne sont-ils pas dans `dependencies` ?

`dependencies` contient seulement ce dont le cœur de `maintai` a besoin pour fonctionner (`config.py`, `data.py`, `train.py`, `predict.py`, `client.py`, `cli.py`). `pytest` et `ruff` ne servent qu'aux développeurs (groupe `dev`). `fastapi` et `uvicorn` ne servent qu'à faire tourner l'API (groupe `api`), et `streamlit` qu'à l'interface (groupe `ui`). Un collègue qui veut seulement la commande `maintai-predict` n'a pas à installer un serveur web.

```
Name: maintai
Version: 0.2.0
Summary: Prédiction de panne de machines à partir de relevés de capteurs
Home-page:
...
Location: C:\Users\top\Desktop\Tp-cantine-repas\TP\TP4\.venv\Lib\site-packages
Editable project location: C:\Users\top\Desktop\Tp-cantine-repas\TP\TP4
Requires: httpx, joblib, numpy, pandas, scikit-learn
```

`maintai-predict 72 6 85 15000` dans `TP\TP4` :

```
Probabilité de panne : 95 % (ALERTE)
```

```
27 passed, 1 warning in 11.67s
```

Depuis un autre dossier (`cd /d %TEMP%`) :

`maintai-predict 72 6 85 15000` affiche « Probabilité de panne : 95 % (ALERTE) ». `python -c "import maintai; print(maintai.__file__)"` affiche `C:\Users\top\Desktop\Tp-cantine-repas\TP\TP4\maintai\__init__.py`. L'installation éditable a ajouté au `.venv` un lien vers le dossier `TP\TP4` : Python trouve `maintai` depuis n'importe quel dossier, et il lit le code directement dans notre dossier de travail, pas dans une copie.

Après modification du message de `maintai/cli.py`, le changement est visible **sans réinstaller**. Comme l'installation est un lien (`-e`, éditable), Python relit à chaque lancement le fichier modifié. Seule une modification de `pyproject.toml` (nouvelle commande, nouvelle dépendance) demande de relancer `pip install -e .`.

## 3. Sprint 2 : construire et installer le wheel

```
maintai-0.2.0-py3-none-any.whl
maintai-0.2.0.tar.gz
```

Contenu du wheel :

```
maintai/__init__.py
maintai/cli.py
maintai/client.py
maintai/config.py
maintai/data.py
maintai/dataset.py
maintai/predict.py
maintai/train.py
maintai/api/__init__.py
maintai/api/main.py
maintai/api/schemas.py
maintai/api/security.py
maintai-0.2.0.dist-info/METADATA
maintai-0.2.0.dist-info/WHEEL
maintai-0.2.0.dist-info/entry_points.txt
maintai-0.2.0.dist-info/top_level.txt
maintai-0.2.0.dist-info/RECORD
```

Ni le modèle, ni les tests, ni `ui/` ne sont dans le wheel : `packages.find` n'inclut que `maintai*`. Le wheel livre du **code**. Le modèle est un fichier produit par l'entraînement, qui change sans que le code change : il se livre à part. Les tests et l'interface ne servent pas à la personne qui utilise la commande.

| Étape | Ce qui s'affiche |
|---|---|
| sans `MAINTAI_MODELS_DIR` | `Modèle introuvable : C:\Users\top\AppData\Local\Temp\essai\.venv\Lib\site-packages\models\model.joblib`, puis « Entraînez-le (python -m maintai.train) ou indiquez son dossier dans MAINTAI_MODELS_DIR. » |
| avec `MAINTAI_MODELS_DIR` vers vos `models` | trois `InconsistentVersionWarning: Trying to unpickle estimator StandardScaler / LogisticRegression / Pipeline from version 1.8.0 when using version 1.9.1`, puis « Probabilité de panne : 95 % (ALERTE) » |
| après `pip install scikit-learn==1.8.0` | « Probabilité de panne : 95 % (ALERTE) », sans aucun avertissement |

D'où vient l'avertissement `InconsistentVersionWarning` ?

`pyproject.toml` demande seulement `scikit-learn>=1.5` : dans l'environnement neuf, pip a installé la dernière version disponible, **1.9.1**. Or le modèle a été enregistré (avec `joblib`) par scikit-learn 1.8.0. La ligne `"sklearn_version": "1.8.0"` de `models/model_info.json` l'indique. Ici, la prédiction restait la même (95 %), mais rien ne le garantit en général. Relire un modèle avec une autre version peut donner des résultats faux, d'où l'avertissement. Livrer un modèle, c'est donc trois choses : le code (le wheel), le modèle (`models/`) et les versions exactes (`requirements.txt`).

## 4. Questions de compréhension

1. **`requirements.txt` et `dependencies`.** `requirements.txt` fige l'environnement exact du projet (`==`) : on y retrouve les mêmes versions sur chaque PC, et un modèle se relit avec la version qui l'a écrit. `dependencies` dit ce dont le package a au minimum besoin (`>=`) : il doit pouvoir s'installer à côté d'autres packages sans tout bloquer.
2. **`pip install -e .` et le wheel.** `-e .` pose un lien vers le dossier de travail : chaque modification est visible tout de suite. C'est pour **développer**. Le wheel est une copie figée du code, dans un seul fichier `.whl` que quelqu'un d'autre installe sans le code source. C'est pour **livrer**.
3. **Point d'entrée.** Une ligne `nom = "module:fonction"` qui demande à pip de créer une commande. Quand on tape `maintai-predict`, la fonction `main` de `maintai/cli.py` est appelée. pip crée `maintai-predict.exe` dans le dossier `Scripts` du `.venv` (`.venv\Scripts\`), qui est dans le PATH quand l'environnement est activé.

## 5. Le rendu Git

- Lien de la pull request : [À COMPLÉTER]
- Le tag `tp4` existe sur GitHub : [oui / non]
- `git status` avant le commit : `dist/`, `build/` ou `maintai.egg-info/` apparaissaient-ils ? non (exclus par le `.gitignore`)

## 6. Ce qui reste flou

[À COMPLÉTER]
