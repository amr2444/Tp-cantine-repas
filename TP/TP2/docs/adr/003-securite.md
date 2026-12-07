# ADR 003 : Transmission de la clé API et origines autorisées

Date : 07/12/2026 · Auteurs : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]

## Contexte
L'API MaintAI ne doit répondre qu'aux programmes autorisés : chaque client présente une clé. Il faut choisir par où cette clé voyage dans la requête, et où elle est rangée côté serveur, sans jamais apparaître dans le code ni dans Git.
Une page web servie sur `http://localhost:5500` doit pouvoir appeler l'API depuis un navigateur ; il faut donc décider quelles origines le navigateur a le droit d'utiliser (CORS), et où cette liste est configurée.

## Options étudiées

### Décision 1 : par où transmettre la clé
1. **Dans l'URL** (`/v1/predict?key=...`) : très simple à tester dans un navigateur. Mais l'URL est enregistrée partout : journaux du serveur et des proxys, historique du navigateur, en-tête `Referer` envoyé à d'autres sites. La clé fuit sans que personne ne s'en aperçoive.
2. **Dans le corps JSON** : la clé n'est plus dans les journaux. Mais elle se mélange aux données du relevé : le schéma `SensorReading` (avec `extra="forbid"`) devrait l'accepter, chaque route devrait la relire, et une requête GET (sans corps) ne pourrait pas être protégée.
3. **Dans un en-tête `X-API-Key`** : séparée des données, non enregistrée dans les journaux d'accès habituels, lisible par une seule dépendance FastAPI (`require_api_key`) appliquée à tout le router. Inconvénient : on ne peut plus tester avec un simple lien ; il faut `/docs`, `curl.exe -H` ou un client.

### Décision 2 : quelles origines autoriser
1. **`*` (toutes les origines)** : aucune configuration, toute page peut appeler l'API. Mais n'importe quel site ouvert dans le navigateur d'un technicien pourrait envoyer des requêtes à l'API avec une clé saisie ou mémorisée.
2. **Une liste explicite, écrite dans le code** : précise, mais il faut modifier le code et redéployer pour chaque nouvelle origine (poste de test, serveur de production).
3. **Une liste explicite, lue dans `.env` (`MAINTAI_CORS_ORIGINS`)** : précise, et chaque environnement (PC de développement, serveur) a sa propre liste sans toucher au code. Inconvénient : il faut relancer uvicorn après chaque modification, et une erreur de saisie (port, `localhost` au lieu de `127.0.0.1`) bloque la page.

## Décision

**Clé dans l'en-tête `X-API-Key`**, comparée avec `secrets.compare_digest` à la valeur `MAINTAI_API_KEY` lue dans `.env`. Absente ou fausse : **401**. Serveur sans clé configurée : **500**, car c'est une erreur de configuration et non du client. `/health` reste public pour la surveillance. Raison principale : une clé ne doit pas fuir dans les journaux, et une seule dépendance protège toutes les routes `/v1`.

**Liste explicite d'origines, lue dans `.env`** : par défaut `http://localhost:5500,http://127.0.0.1:5500`. Raison principale : seule la page du projet doit pouvoir appeler l'API depuis un navigateur, et la liste doit changer d'un environnement à l'autre sans modifier le code.

Ce que l'autre option ferait perdre :
- la clé dans l'URL ferait perdre le secret (journaux, historique) ; dans le corps, elle ferait perdre la séparation entre données et authentification ;
- `*` ferait perdre la protection du navigateur contre les sites tiers ; une liste dans le code ferait perdre la possibilité de configurer chaque environnement sans redéployer.

## Conséquences
- **Facilité** : un seul endroit vérifie la clé ; `.env` n'est jamais commité (`.gitignore`), `.env.example` documente les variables. Les tests utilisent leur propre clé (`test-key`).
- **Plus difficile** : chaque client doit connaître la clé et l'envoyer dans l'en-tête ; une nouvelle origine demande de modifier `.env` puis de relancer uvicorn.
- **À surveiller** : `git status` avant chaque commit (`.env` ne doit pas apparaître) ; une clé commitée une seule fois doit être changée. CORS ne protège que les navigateurs : `curl.exe` ou un programme Java passent sans question CORS, c'est la clé qui les arrête. Une clé unique pour tous les clients ne permet pas de savoir qui appelle ni de retirer l'accès à un seul client (autorisation, 403, hors TP2).
