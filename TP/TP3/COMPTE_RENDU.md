# Compte rendu · TP2 : tester, sécuriser et appeler l'API MaintAI

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

---

## 1. Activité 1 : casser son API (dans `TP/TP1`)

| Requête | Ce qui ne va pas | Code prévu | Code obtenu |
|---|---|---|---|
| 1 | champ manquant : `load_pct` absent | 422 | 422 |
| 2 | valeur absurde : `"load_pct": 250` (borne : 150) | 422 | 422 |
| 3 | texte au lieu d'un nombre : `"temperature_c": "chaud"` | 422 | 422 |
| 4 | champ en trop : `"pression_bar": 3.0` | 422 | 422 |
| 5 | mauvaise route : `POST /v1/predicte` | 404 | 404 |

Une de vos prévisions était-elle fausse ? Laquelle, et pourquoi ?

Non. Le seul cas discutable était le champ en trop : sans `extra="forbid"` dans `SensorReading`, Pydantic l'aurait ignoré en silence et l'API aurait répondu 200. C'est cette option qui le transforme en 422. Pour la mauvaise route, l'erreur arrive avant toute validation : FastAPI ne trouve aucune route, donc 404, même si le corps est valide.

Dernière ligne de `python -m pytest` avec `tests/test_casser.py` (dans `TP/TP1`) :

```
tests\test_api.py .......
tests\test_casser.py .....
tests\test_data.py ...
tests\test_train.py ...
18 passed, 1 warning in 1.90s
```

À quoi sert `@pytest.mark.parametrize` ? Combien de tests pytest compte-t-il pour votre fonction, et pourquoi ?

`parametrize` lance la même fonction de test une fois par ligne de la liste `CAS_REFUSES`, en lui passant les valeurs de la ligne. On écrit la logique une seule fois et on ajoute un cas en ajoutant une ligne. Pytest compte **5 tests** pour cette seule fonction, un par cas, chacun nommé dans le rapport (`test_requete_refusee[champ manquant-...]`). Si un cas échoue, on sait lequel, sans que les autres soient interrompus.

## 2. ruff

Sortie de `ruff check .` dans `TP/TP1` :

Premier passage :

```
UP017 [*] Use `datetime.UTC` alias
  --> maintai\train.py:58:36
58 |         "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
help: Convert to `datetime.UTC` alias
Found 1 error.
[*] 1 fixable with `--fix`.
```

Après `ruff check . --fix` (deux fois : la première correction laisse l'import `timezone` inutilisé, que la seconde supprime) :

```
All checks passed!
```

Dans `TP/TP2`, `ruff check . --fix` a corrigé 4 problèmes du même genre (`Found 4 errors (4 fixed, 0 remaining).`), puis `All checks passed!`.

Quelle différence entre `ruff check .` et `python -m pytest` ? Que vérifie chacun ?

`ruff` **lit** le code sans l'exécuter : il signale ce qui est mal écrit (import inutile F401, imports mal rangés I001, variable jamais utilisée). `pytest` **exécute** le code et vérifie qu'il fait ce qu'on attend (un relevé à 500 °C donne 422). Un code peut être bien écrit et faux (ruff vert, pytest rouge), ou correct mais mal écrit (l'inverse). On lance ruff avant chaque commit et pytest avant chaque push.

## 3. Mise en place du TP2 (dans `TP/TP2`)

```
2 failed, 16 passed
```

(Résultat indiqué par le polycopié pour le starter : nous avons copié le starter déjà complété, nous n'avons donc pas relancé pytest sur la version vide.)

Quels sont les deux tests qui échouent, et que reçoivent-ils au lieu de 401 ?

`test_missing_key_is_rejected` et `test_wrong_key_is_rejected` (dans `tests/test_security.py`). Ils reçoivent **200** : rien ne vérifie encore la clé, donc l'API prédit pour n'importe qui.

## 4. La clé API (sprint 1)

Votre fonction `require_api_key()` (`maintai/api/security.py`) :

```python
def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Refuse la requête si la clé est absente ou fausse."""
    cle_attendue = get_settings().api_key
    if cle_attendue is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MAINTAI_API_KEY n'est pas configurée : relancez uvicorn avec --env-file .env",
        )
    if x_api_key is None or not secrets.compare_digest(x_api_key, cle_attendue):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API absente ou invalide",
        )
```

Votre ligne `router = ...` dans `maintai/api/main.py` :

```python
router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])
```

Après avoir écrit `security.py` seul (sans toucher au router), combien de tests échouent ? Pourquoi ?

Toujours **2**. La fonction existe, mais aucune route ne l'appelle : FastAPI ne l'exécute que si elle est déclarée comme dépendance. Écrire la vérification ne suffit pas, il faut la brancher.

Dernière ligne de `python -m pytest` à la fin du sprint 1 :

```
23 passed, 1 warning in 2.07s
```

(18 tests du TP2, plus les 5 cas de `test_casser.py`, déjà copié dans `TP/TP2/tests` au moment du lancement.)

| Requête | Code obtenu | Réponse (le corps JSON) |
|---|---|---|
| `GET /health`, sans clé | 200 | `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict`, relevé normal, sans clé | 401 | `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict`, relevé normal, fausse clé | 401 | `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict`, relevé normal, bonne clé | 200 | [À COLLER : `{"failure_probability":…,"alert":…,"threshold":0.3,"model_version":"…"}`] |
| `POST /v1/predict`, 500 °C, sans clé | 401 | `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict`, 500 °C, bonne clé | 422 | `{"detail":[{"type":"less_than_equal","loc":["body","temperature_c"],…}]}` |

500 °C sans clé et 500 °C avec la clé ne donnent pas le même code. Pourquoi ?

Les contrôles s'enchaînent dans un ordre fixe : la route (404), puis la clé (401), puis les données (422), puis le modèle (503). Le premier qui échoue donne la réponse. Sans clé, la requête est arrêtée à l'étape 2 : l'API ne regarde même pas la température. Avec la clé, elle passe l'étape 2 et c'est le schéma qui la refuse.

Relancez uvicorn **sans** `--env-file .env` et envoyez un relevé avec votre clé. Quel code obtenez-vous, et pourquoi ce n'est pas 401 ?

**500**, avec le message « MAINTAI_API_KEY n'est pas configurée ». Sans `.env`, le serveur n'a aucune clé à laquelle comparer. Ce n'est pas la faute du client (401 dirait « votre clé est fausse »), c'est une erreur de configuration du serveur. Refuser tout le monde avec 500 est plus sûr que d'accepter tout le monde.

## 5. La page web (sprint 2)

```javascript
document.getElementById("go").addEventListener("click", async () => {
  const reading = Object.fromEntries(FEATURES.map(f => [f, Number(document.getElementById(f).value)]));
  const adresse = `${document.getElementById("url").value.replace(/\/$/, "")}/v1/predict`;
  const cle = document.getElementById("key").value;
  try {
    const resp = await fetch(adresse, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": cle },
      body: JSON.stringify(reading),
    });
    const data = await resp.json();
    if (!resp.ok) {
      const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      show("err", `Erreur ${resp.status} : ${detail}`);
      return;
    }
    const pct = Math.round(data.failure_probability * 100);
    if (data.alert) {
      show("alert", `ALERTE : probabilité de panne ${pct} % (seuil ${data.threshold})`);
    } else {
      show("ok", `Pas d'alerte : probabilité de panne ${pct} % (seuil ${data.threshold})`);
    }
  } catch (e) {
    show("err", `API injoignable (arrêtée, ou origine refusée par CORS) : ${e.message}`);
  }
});
```

| Essai | Ce qu'affiche la page |
|---|---|
| relevé normal, bonne clé | [À VÉRIFIER] encadré vert ou rouge : « … probabilité de panne XX % (seuil 0.3) » |
| 500 °C, bonne clé | encadré orange : « Erreur 422 : [{"type":"less_than_equal",…}] » |
| relevé normal, fausse clé | encadré orange : « Erreur 401 : Clé API absente ou invalide » |

**Expérience CORS.** Servez la page sur le port 5501. Que dit la page, et que dit la console (F12) ?

La page affiche « API injoignable … Failed to fetch ». La console indique que la requête vers `http://localhost:8000/v1/predict` depuis l'origine `http://localhost:5501` a été bloquée par la politique CORS : la réponse à la requête préalable `OPTIONS` ne contient pas d'en-tête `Access-Control-Allow-Origin`. Le POST n'est jamais envoyé.

Pourquoi `curl.exe` obtient-il une réponse alors que la page du port 5501 est bloquée ?

CORS est une règle **du navigateur**, pas de l'API : c'est le navigateur qui demande la permission (`OPTIONS`) et qui bloque. `curl.exe` n'est pas un navigateur, il n'envoie pas de requête `OPTIONS` et ignore CORS. Pour lui, seule la clé compte. CORS protège l'utilisateur contre une page malveillante qui utiliserait son navigateur ; ce n'est pas une protection de l'API, d'où la nécessité de la clé.

## 6. Les tests de l'activité 1 dans le TP2

Sans `headers=HEADERS`, **4 tests échouent avec 401** : les quatre cas qui attendent 422 sont arrêtés au contrôle de la clé, avant la validation des données. Le cas « mauvaise route » passe quand même : la route est contrôlée avant la clé, donc `/v1/predicte` donne toujours 404.

```
tests\test_api.py .......
tests\test_casser.py .....
tests\test_data.py ...
tests\test_security.py .....
tests\test_train.py ...
23 passed, 1 warning in 2.07s
```

L'avertissement `StarletteDeprecationWarning` (httpx2) vient de la version de Starlette installée, pas de notre code.

## 7. Questions de compréhension

1. **401 et 422 ; 401 et 403.** 401 : on ne sait pas qui appelle (clé absente ou fausse). 422 : on sait qui appelle, mais les données envoyées sont refusées par le schéma. 403 : on sait qui appelle, mais il n'a pas le droit de faire cette action (autorisation, hors TP2).
2. **La clé hors du code et de Git.** Tout ce qui est commité reste dans l'historique pour toujours et part sur GitHub : la clé serait lisible par toute personne ayant accès au dépôt, même après suppression du fichier. `.env` contient la vraie clé et les vraies origines ; il est ignoré par Git. `.env.example` contient de fausses valeurs (`changez-moi`) et indique quelles variables configurer ; c'est lui qui est commité.
3. **En-tête plutôt qu'URL.** L'URL est recopiée partout : journaux du serveur et des proxys, historique du navigateur, favoris, en-tête `Referer`. Un en-tête n'est pas enregistré par défaut et n'est pas affiché.
4. **`secrets.compare_digest`.** `==` s'arrête au premier caractère différent : une clé dont les premiers caractères sont justes est refusée un peu plus lentement. En mesurant ces durées, un attaquant pourrait deviner la clé caractère par caractère. `compare_digest` met le même temps quelle que soit la position de l'erreur.
5. **Origine.** Le triplet schéma + domaine + port (`http` + `localhost` + `5500`). `http://localhost:5500` et `http://localhost:8000` ne sont **pas** la même origine : le port diffère. Une page de l'une qui appelle l'autre déclenche donc CORS.

## 8. Le rendu Git

- Lien de la pull request : [À COMPLÉTER]
- Le tag `tp2` existe sur GitHub : [oui / non]
- `git status` avant le commit : le fichier `.env` apparaissait-il ? non (il est dans `.gitignore`)
- Qui a relu la pull request, et quel commentaire a-t-il laissé ?
  [À COMPLÉTER]

## 9. Ce qui reste flou

[À COMPLÉTER avec vos propres mots]
