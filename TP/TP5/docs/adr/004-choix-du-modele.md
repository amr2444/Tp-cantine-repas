# ADR 004 : Choix du modèle et du seuil d'alerte

Date : 07/12/2026 · Auteurs : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]

## Contexte
MaintAI doit annoncer les pannes avant qu'elles arrivent. Pour l'atelier, une panne manquée (faux négatif) coûte un arrêt de production et parfois une réparation lourde ; une fausse alerte (faux positif) coûte seulement l'inspection d'une machine saine. Il faut choisir un modèle et un seuil d'alerte, et pouvoir prouver sur quelles données et avec quels résultats ce choix a été fait. Notre étude de conception (séance 3) fixe le critère d'acceptation : **rappel ≥ 0,75 et précision ≥ 0,50** sur le jeu de test.

## Options étudiées
Mesures relevées dans `mlflow ui` (expérience `maintai`), toutes sur la v1 des données (5000 relevés, 4000 pour l'entraînement, 1000 pour le test) :

| Run | Modèle | C | Seuil | recall | precision | accuracy |
|---|---|---|---|---|---|---|
| baseline | toujours « pas de panne » | — | — | 0,000 | — | 0,864 |
| 1 | régression logistique | 1,0 | 0,3 | 0,750 | 0,622 | 0,904 |
| 2 | régression logistique | 0,01 | 0,3 | 0,691 | 0,653 | 0,908 |
| 3 | régression logistique | 1,0 | **0,2** | **0,838** | 0,543 | 0,882 |
| 4 | forêt aléatoire (200 arbres) | — | 0,3 | 0,728 | 0,562 | 0,886 |

1. **Régression logistique, seuil 0,3 (réglage par défaut)** : bon équilibre entre recall et précision. Mais une panne sur quatre est manquée.
2. **Régression logistique très régularisée (C = 0,01)** : la meilleure accuracy, mais elle manque encore plus de pannes (recall 0,691).
3. **Régression logistique, seuil 0,2** : le meilleur recall (environ 84 pannes sur 100 annoncées), au prix de plus de fausses alertes (précision 0,543).
4. **Forêt aléatoire** : plus lourde, plus lente, plus difficile à expliquer à un technicien, et pourtant moins bonne que la régression logistique au même seuil (recall et précision plus bas).

## Décision
**Régression logistique (C = 1,0), seuil d'alerte 0,2.** La contrainte qui justifie ce choix est le coût asymétrique des erreurs : une panne manquée coûte bien plus cher qu'une fausse alerte, donc on maximise le recall. La forêt aléatoire n'apporte rien sur nos données. C'est le seul réglage qui satisfait le critère de l'étude de conception (rappel 0,838 ≥ 0,75, précision 0,543 ≥ 0,50) : au seuil 0,3, le rappel (0,750) est tout juste à la limite. En séance 3, nous obtenions le même compromis avec `class_weight="balanced"` (rappel 0,847, précision 0,527) ; régler le seuil donne le même effet sans changer l'algorithme ni ses coefficients.

- Identifiant du run MLflow : `6b60d4adb9864334a1a8ebfa3ec3aef3`
- `data_md5` des données utilisées : `73e0b7cb3c6f795c70c3ddf970b99c15` (reçu `data/sensors.csv.dvc` du commit `02b3411` « Données v1 »)

Le seuil est une option de l'entraînement (`python -m maintai.train --threshold 0.2`, ou `MAINTAI_THRESHOLD=0.2` au moment de l'entraînement) : il est enregistré avec le modèle dans `models/model_info.json`, et l'API le relit au démarrage. Le changer demande de relancer l'entraînement (quelques secondes), pas de modifier le code. La CI doit donc entraîner avec `--threshold 0.2` pour que le modèle déployé utilise ce seuil (corrigé en v0.5.1, voir l'ADR 006).

## Conséquences
- **Ce que nous acceptons en échange** : un peu moins d'une alerte sur deux est fausse (précision 0,543), et l'accuracy baisse de 0,904 à 0,882. Les techniciens feront plus d'inspections inutiles, ce qu'il faut leur expliquer pour qu'ils ne finissent pas par ignorer les alertes.
- **Ce qui est facilité** : le modèle reste simple, rapide et explicable (un coefficient par capteur). Le run MLflow donne son `requirements.txt` exact, et le `data_md5` permet de retrouver ses données avec `git checkout` + `dvc checkout`.
- **À surveiller** : la précision réelle à l'atelier (si les fausses alertes deviennent trop nombreuses, remonter le seuil à 0,25). Il faudra aussi réévaluer le choix sur un **même** jeu de test quand de nouvelles données arriveront (v2), et surveiller la dérive des données, car le modèle peut se dégrader sans changement de code.
