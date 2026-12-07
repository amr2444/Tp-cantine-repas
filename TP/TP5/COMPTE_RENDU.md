# Compte rendu · TP5 : suivre les entraînements (MLflow) et versionner les données (DVC)

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP5.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP5`)

Dernière ligne de `python -m pytest` après `pip install -r requirements.txt` et `pip install -e .` :

```
5 failed, 27 passed
```

(Résultat indiqué par le polycopié pour le starter : nous avons copié le starter déjà complété.)

Quels tests échouent, et pourquoi ?

Les cinq tests de `tests/test_tracking.py`. `log_run` renvoie encore `""` sans rien enregistrer : `mlflow.search_runs` ne trouve aucun run dans l'expérience `maintai`, donc chaque test qui lit le dernier run échoue (« aucun run MLflow : log_run n'a rien enregistré »).

Avant `pip install -e .`, où pointait le package `maintai` installé dans l'environnement ? Et après ?

Avant, vers `TP\TP4` : l'installation éditable du TP4 pose un lien vers le dossier du TP4, et `pip show maintai` affichait la version 0.2.0. Le test `test_installed_version_matches_the_code` échouait donc (0.2.0 installée, 0.3.0 dans le code). Après, le lien pointe vers `TP\TP5` (version 0.3.0) : c'est le code du TP5 qui est importé, depuis n'importe quel dossier.

## 2. Sprint 1 : MLflow

Votre fonction `log_run` (`maintai/tracking.py`) :

```python
def log_run(params: dict, metrics: dict, model, X_example, data_path: Path) -> str:
    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run() as run:
        mlflow.log_params(params)
        mlflow.log_param("data_md5", file_md5(data_path))
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(
            model,
            name="model",
            input_example=X_example,
            skops_trusted_types=TRUSTED_TYPES,
        )
    return run.info.run_id
```

Dernière ligne de `python -m pytest` à la fin du sprint 1 :

```
32 passed, 6 warnings in 39.96s
```

Les 6 avertissements viennent de MLflow et de ses dépendances (`codecs.open() is deprecated`), pas de notre code.

Vos runs (au moins quatre), relevés dans `mlflow ui` (mode « Model training ») :

| Commande | recall | precision | accuracy |
|---|---|---|---|
| `python -m maintai.train` | 0.750 | 0.622 | 0.904 |
| `python -m maintai.train --C 0.01` | 0.691 | 0.653 | 0.908 |
| `python -m maintai.train --threshold 0.2` | 0.838 | 0.543 | 0.882 |
| `python -m maintai.train --model forest` | 0.728 | 0.562 | 0.886 |
| baseline (toujours « pas de panne ») | 0.000 | — | 0.864 |

Valeurs relevées dans `mlflow ui` (colonnes Metrics et Parameters). Run retenu (`--threshold 0.2`) : `6b60d4adb9864334a1a8ebfa3ec3aef3`.

Quel run choisiriez-vous pour MaintAI, et pourquoi ? (Rappel : une panne manquée coûte plus cher qu'une fausse alerte.)

**La régression logistique (C = 1) avec le seuil 0,2.** Son recall est le plus élevé (0,838) : sur 100 pannes réelles, elle en annonce environ 84, contre 75 au seuil 0,3. En échange, la précision baisse (0,543 : un peu moins d'une alerte sur deux est fausse) et l'accuracy aussi (0,882). Comme une panne manquée coûte un arrêt de production, et une fausse alerte seulement une inspection, ce compromis est le bon. La forêt aléatoire n'est **pas** meilleure ici : recall 0,728 et précision 0,562, toutes deux inférieures à la régression logistique au même seuil, pour un modèle plus lourd et plus difficile à expliquer. Les données synthétiques suivent une relation presque linéaire, ce qui avantage la régression logistique. Régulariser davantage (`--C 0.01`) fait perdre du recall : à éviter. L'accuracy est trompeuse : la baseline, qui ne prédit jamais de panne, atteint déjà 0,864.

Dans `mlflow ui`, ouvrez le modèle d'un run. Quelle version de scikit-learn est indiquée dans son `requirements.txt` ? Quel problème du TP4 cela règle-t-il ?

`scikit-learn==1.8.0`. MLflow enregistre avec chaque modèle les versions exactes des bibliothèques qui l'ont produit. Au TP4, le wheel installait la dernière version de scikit-learn et le modèle se relisait avec une autre version (`InconsistentVersionWarning`). Maintenant, on sait exactement quoi installer pour relire un modèle donné.

Où MLflow enregistre-t-il les runs sur votre disque ? Ces fichiers vont-ils dans Git ? Pourquoi ?

Dans `TP\TP5\mlflow.db` (paramètres, métriques et tags, dans une base SQLite) et dans `TP\TP5\mlruns\` (les modèles et leur `requirements.txt`). Ils ne vont pas dans Git (`.gitignore`) : ce sont des fichiers produits, binaires et volumineux, qui grossissent à chaque entraînement. Ils se régénèrent en relançant les entraînements, et en équipe on utiliserait un serveur MLflow partagé plutôt que Git.

## 3. Sprint 2 : DVC

Contenu de `data/sensors.csv.dvc` après `dvc add data/sensors.csv` :

```
outs:
- md5: 73e0b7cb3c6f795c70c3ddf970b99c15
  size: 126815
  hash: md5
  path: sensors.csv
```

C'est exactement le md5 donné en exemple par le polycopié : le générateur de données est reproductible (même graine, mêmes 5000 relevés).

Comparez la valeur `md5` de ce fichier au paramètre `data_md5` de votre dernier run MLflow. Que constatez-vous ?

C'est **la même valeur**. `file_md5` calcule l'empreinte du fichier comme DVC. Le run MLflow et le reçu DVC sont donc reliés : à partir du `data_md5` d'un run, on retrouve dans `git log -- data/sensors.csv.dvc` le commit dont le reçu porte ce md5, puis `dvc checkout` (ou `dvc pull`) ramène exactement les données d'entraînement.

Pourquoi `data/sensors.csv` ne va pas dans Git, alors que `data/sensors.csv.dvc` y va ?

Git est fait pour du texte qui change par petites lignes : il garderait pour toujours chaque version d'un fichier de données de plusieurs centaines de Mo, ce qui alourdit le dépôt pour tout le monde. Le `.dvc` est un reçu de quelques lignes (md5, taille, chemin) : Git versionne le reçu, DVC range le fichier dans son cache puis dans le stockage.

Après `python -m maintai.dataset --n 8000 --seed 7`, que dit `dvc status` ?

```
[À COLLER — attendu :
data\sensors.csv.dvc:
        changed outs:
                modified:           data\sensors.csv]
```

Le fichier ne correspond plus à son reçu : DVC voit qu'une nouvelle version n'a pas encore été enregistrée.

| Version | Commit Git (`git log --oneline`) | md5 (8 premiers caractères) | Nombre de lignes |
|---|---|---|---|
| v1 | `02b3411` « Données v1 » | `73e0b7cb` | 5000 |
| v2 | `f1617d1` « Données v2 » | `93fdeef2` | 8000 |

Revenez à la v1 (`git checkout <commit> -- data/sensors.csv.dvc`, puis `dvc checkout`). Combien de lignes contient `data/sensors.csv` ? Puis revenez à la v2.

**5000 lignes** (hors en-tête) : `git checkout` remet l'ancien reçu, `dvc checkout` remet le fichier correspondant depuis le cache, en quelques secondes. Le retour à la v2 (`git checkout HEAD -- data/sensors.csv.dvc` puis `dvc checkout`) redonne 8000 lignes. Git choisit le reçu, DVC ramène le fichier qui lui correspond.

Supprimez `data/sensors.csv` et le dossier `.dvc/cache`, puis lancez `dvc pull`. Que se passe-t-il ?

```
A       data\sensors.csv
1 file fetched and 1 file added
```

DVC lit le reçu, télécharge le fichier depuis le stockage (`%USERPROFILE%\dvc-stockage`) vers le cache, puis le remet dans `data/` : on retrouve les 8000 lignes de la v2. C'est la situation d'un coéquipier qui clone le dépôt : Git lui donne le reçu, `dvc pull` lui donne les données.

## 4. Relier modèle et données

Entraînez un modèle sur la v2. Dans `mlflow ui`, comparez ce run à celui de la v1 avec les mêmes réglages :

| Run | data_md5 (8 caractères) | n_train | recall | precision |
|---|---|---|---|---|
| v1 (seuil 0,2) | `73e0b7cb` | 4000 | 0.838 | 0.543 |
| v2 (seuil 0,2) | `93fdeef2` | 6400 | 0.824 [À VÉRIFIER dans mlflow ui] | 0.567 [À VÉRIFIER] |

Peut-on dire que le modèle v2 est « meilleur » ? Pourquoi faut-il être prudent en comparant deux runs entraînés sur des données différentes ?

Non. Le recall v2 est même légèrement plus bas (0,824 contre 0,838), la précision un peu plus haute (0,567 contre 0,543). Mais les deux runs ne sont **pas évalués sur le même jeu de test** : chacun est mesuré sur 20 % de ses propres données (1000 relevés pour la v1, 1600 pour la v2, générés avec une autre graine). Un écart de 0,01 sur environ 140 à 220 pannes de test, c'est une ou deux pannes : c'est du bruit. Pour comparer deux modèles, il faut les mesurer sur les mêmes données de test.

## 5. Décision : l'ADR 004

Voir `docs/adr/004-choix-du-modele.md` : régression logistique, C = 1, seuil 0,2, entraînée sur la v1 des données.

## 6. Questions de compréhension

1. Quelle différence entre Git, DVC et MLflow ? Que versionne chacun ?
   Git versionne le **code** et les petits fichiers texte, dont les reçus `.dvc`. DVC versionne les **fichiers de données**, rangés hors de Git (cache puis stockage), retrouvés grâce au reçu. MLflow garde la trace de chaque **entraînement** : paramètres, empreinte des données, métriques, modèle et versions exactes des bibliothèques. Les trois sont reliés : `data_md5` d'un run = `md5` d'un reçu `.dvc` = un commit Git.
2. Pourquoi le stockage DVC est-il ajouté avec `--local` dans ce TP ? Que faudrait-il pour que tout le groupe partage les mêmes données ?
   Le stockage est un dossier de **notre** PC (`%USERPROFILE%\dvc-stockage`) : son chemin n'a pas de sens sur un autre PC. `--local` l'écrit dans `.dvc/config.local`, ignoré par Git. Pour partager, il faudrait un stockage commun à tous (S3, Google Drive, Azure, serveur SSH), déclaré sans `--local` pour que son adresse soit commitée ; chacun ferait alors `dvc pull`.
3. Livrer un modèle, c'est trois choses (TP4). Lesquelles, et où sont-elles maintenant ?
   Le **code** : dans Git (et dans le wheel). Le **modèle** : dans un run MLflow, retrouvé par son identifiant. Les **versions exactes** : dans le `requirements.txt` enregistré par MLflow avec le modèle. S'y ajoutent les **données** d'entraînement : dans DVC, retrouvées par le `data_md5` du run.

## 7. Le rendu Git

- Lien de la pull request : [À COMPLÉTER]
- Le tag `tp5` existe sur GitHub : [oui / non]
- `git status` avant le commit : `mlflow.db`, `mlruns/`, `data/sensors.csv` ou `.dvc/cache` apparaissaient-ils ? non

## 8. Ce qui reste flou

[À COMPLÉTER]
