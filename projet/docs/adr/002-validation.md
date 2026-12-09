# ADR 002 : Découpage temporel et validation

Date : 09/12/2026 · Auteurs : Benlaama Issam, El Bellaloui Amr

## Contexte
Les données sont une série horaire (2016-2017) dont chaque valeur dépend des précédentes, et le modèle utilise la consommation passée (lags, moyennes glissantes). En production, il prévoit **le lendemain** à partir **du passé**. Une évaluation qui laisse le modèle voir des heures postérieures à celles qu'il prévoit donne des scores trop optimistes (fuite temporelle).

## Options étudiées
1. **Découpage aléatoire (train_test_split)** : le plus courant, mais des heures de test se retrouvent entre deux heures d'entraînement du même jour ; le modèle « connaît » la veille et le lendemain. Les scores sont faux.
2. **Validation croisée temporelle (`TimeSeriesSplit`)** : plusieurs découpages successifs, toujours passé → futur ; estimation plus stable, mais plus longue et plus compliquée à expliquer.
3. **Trois périodes fixes, dans l'ordre du temps** : entraînement sur 2016, validation sur le 1er semestre 2017 (choisir le modèle), test sur le 2e semestre 2017 (mesure finale, utilisée une seule fois).

## Décision
**Trois périodes fixes, dans l'ordre du temps (option 3)** : `DEBUT_VALIDATION = "2017-01-01"`, `DEBUT_TEST = "2017-07-01"` (`config.py`). Le modèle est choisi sur la validation, puis réentraîné sur entraînement + validation avant la mesure sur le test.

Deux règles complètent le découpage pour qu'aucune information du futur n'entre dans le modèle :
- les variables historiques ont **au moins 24 h** (`lag_24`, `lag_48`, `lag_168`, moyennes glissantes décalées de 24 h), car on prévoit jusqu'à 24 h à l'avance ;
- le nettoyage ne bouche que les **trous de 6 h au plus** ; un trou plus long est laissé vide, et ses heures sont écartées (pas de valeur inventée).

Un test automatique vérifie chacune de ces règles (`tests/test_data.py`).

Raison principale : mesurer le modèle dans les conditions réelles d'usage (prévoir un futur inconnu), avec un découpage que tout le monde comprend et peut refaire.

## Conséquences
- **Facilité** : scores honnêtes, découpage reproductible et lisible dans `config.py`.
- **Plus difficile** : une seule mesure de test, sur un seul semestre (été-automne) : elle ne dit rien de l'hiver. `TimeSeriesSplit` reste une amélioration à faire.
- **À surveiller** : la température utilisée pour le jour prévu est la température **mesurée** ; en production, ce sera une **prévision** météo, moins précise : les erreurs réelles seront un peu plus grandes que celles du test.
