# ADR 003 : Contrat de l'API et protection par clé

Date : 09/12/2026 · Auteurs : El Bellaloui Amr

## Contexte
L'interface Streamlit, et demain un tableau de bord ou une GTB, doivent obtenir la prévision d'un jour sans connaître le modèle. Il faut fixer le contrat de l'API (ce qu'on envoie, ce qu'on reçoit, les codes d'erreur) et empêcher n'importe qui de l'utiliser.

## Options étudiées
1. **Le client envoie toutes les variables** (lags, moyennes, calendrier) : l'API reste sans état, mais chaque client doit recalculer les variables exactement comme `data.py` ; une erreur côté client donne une prévision fausse sans message d'erreur.
2. **Le client envoie seulement une date** ; l'API calcule les variables à partir de l'historique du bâtiment qu'elle charge au démarrage : contrat minimal, une seule implémentation des variables (celle de l'entraînement). Inconvénient : l'API doit avoir accès aux données.

Pour la protection : clé dans l'URL (fuit dans les journaux), dans le corps (mélangée aux données), ou dans l'en-tête `X-API-Key`.

## Décision
**`POST /v1/prevision` avec `{"date": "AAAA-MM-JJ"}`** ; la réponse donne les 24 heures (prévision, consommation réelle si connue, baseline J-7), le total, le pic et la période (`test` ou `entrainement`). **Clé dans l'en-tête `X-API-Key`**, lue dans `.env` (`API_KEY`), comparée avec `secrets.compare_digest`. `GET /health` reste public.

| Situation | Code |
|---|---|
| route inconnue | 404 |
| clé absente ou fausse | 401 |
| date absente, impossible (30 février) ou champ en trop | 422 |
| date sans assez d'historique ou hors des données | 404 |
| modèle absent (non entraîné, ou refusé par l'ADR 001) | 503 |
| serveur sans clé configurée | 500 |

Raison principale : les variables doivent être calculées par le même code qu'à l'entraînement, sinon la prévision est fausse sans que personne le voie.

## Conséquences
- **Facilité** : un client se réduit à un appel avec une date ; les codes d'erreur disent quoi corriger. Le `/v1` permet de changer le contrat plus tard (`/v2`) sans casser les clients.
- **Plus difficile** : l'API ne prévoit que les jours présents dans les données ; pour prévoir vraiment demain, il faudra lui fournir la consommation du jour et la température prévue (nouvelle route).
- **À surveiller** : `.env` ne doit jamais être commité ; CORS n'autorise que l'interface (`CORS_ORIGINS`).
