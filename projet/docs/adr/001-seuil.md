# ADR 001 : Critère d'acceptation du modèle (seuil de 10 %)

Date : 09/12/2026 · Auteurs : Benlaama Issam, El Bellaloui Amr

## Contexte
Un modèle de prévision n'a de valeur que s'il fait mieux que ce que le gestionnaire ferait sans lui. La méthode la plus simple est de reprendre la consommation de la même heure, une semaine avant : elle capte déjà le rythme horaire et le rythme de la semaine d'un bâtiment de bureaux. Il faut fixer, **avant** de regarder les résultats du test, à partir de quel gain un modèle mérite d'être mis en service.

## Options étudiées
1. **Accepter tout modèle meilleur que la baseline** : simple, mais un gain de 1 % ne justifie ni la maintenance d'un modèle, ni le risque d'une erreur de configuration ; sur un seul semestre de test, un tel écart peut venir du hasard.
2. **Un seuil absolu en kWh** (par exemple MAE < 20 kWh) : parlant, mais il dépend de la taille du bâtiment et ne se transpose pas à un autre bâtiment du jeu de données.
3. **Un gain relatif sur la MAE : au moins 10 % de moins que la baseline**, mesuré sur le jeu de test (2e semestre 2017) : indépendant de la taille du bâtiment, et assez grand pour ne pas venir d'une fluctuation.

## Décision
**Le modèle est accepté si sa MAE sur le jeu de test est inférieure d'au moins 10 % à celle de la baseline « même heure, 7 jours avant »** (`SEUIL_GAIN_MAE = 0.10` dans `config.py`). La MAE est la métrique principale parce qu'elle se lit en kWh et s'explique au gestionnaire ; la RMSE (qui pénalise les pics ratés) et la MAPE (comparable entre bâtiments) sont suivies à côté.

Raison principale : le critère doit rester valable si l'on change de bâtiment (variable `BATIMENT`), et prouver un gain réel par rapport à la méthode qui ne coûte rien.

`train.py` applique la règle lui-même : si le gain est inférieur à 10 %, le modèle **n'est pas sauvegardé** (seul `metriques.json` est écrit, avec `"accepte": false`), et l'API ne peut pas le servir.

Résultat obtenu sur Hog_office_Betsy (`python -m monprojet.train`) :

| | MAE validation (S1 2017) | MAE test (S2 2017) | RMSE test | MAPE test |
|---|---|---|---|---|
| baseline « J-7 » | 170,4 kWh | 330,9 kWh | 516,3 | 67,7 % |
| régression linéaire | 142,3 kWh | — | — | — |
| **gradient boosting** (retenu) | **105,8 kWh** | **181,5 kWh** | 273,5 | 35,3 % |

Gain de MAE sur le test : **45,2 %** ≥ 10 % → **accepté**. Le gradient boosting a été choisi sur la validation (MAE la plus basse), puis mesuré une seule fois sur le test.

## Conséquences
- **Facilité** : la décision de mise en service est automatique et reproductible ; un réentraînement qui se dégrade ne remplace pas un bon modèle.
- **Plus difficile** : 10 % est un choix d'équipe, pas une valeur métier ; un gestionnaire pourrait exiger plus. Un modèle refusé laisse l'API sans modèle (503) tant qu'on n'en a pas un meilleur.
- **À surveiller** : l'écart entre validation (105,8 kWh) et test (181,5 kWh) : le 2e semestre 2017 est plus difficile, même pour la baseline (170 → 331 kWh), ce qui montre que l'erreur dépend fortement de la période. Le gain mesuré sur le seul 2e semestre 2017 (été et automne) ; refaire la mesure sur d'autres périodes (validation croisée temporelle) avant d'en tirer une conclusion pour l'hiver.
