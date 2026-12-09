# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** [À COMPLÉTER]  ·  **Membres :** EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]  ·  **Date :** 07/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP8.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
[À COLLER — qwen2.5:1.5b et qwen3-embedding:0.6b]
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
[À COLLER — attendu : 16 failed, 57 passed]
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 1 ou 2 sur 5 (le petit modèle entoure souvent son JSON de ```json, ou invente des valeurs de symptôme hors liste)  ·  Avec : 5 sur 5 (le schéma imposé par `format` empêche le modèle d'écrire autre chose qu'un JSON conforme)

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"] = Field(
        description="Le symptôme principal, une seule valeur de la liste"
    )
    urgence: int = Field(ge=1, le=3, description="1 : peut attendre, 2 : dans la journée, 3 : tout de suite")
    temperature_c: float | None = Field(
        default=None, ge=-20, le=150, description="Température mesurée en °C, si le message en donne une"
    )


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for essai in range(2):
        brut = llm(consigne)
        try:
            # model_validate_json lit le JSON ET vérifie chaque règle du formulaire
            return Incident.model_validate_json(brut)
        except ValidationError as err:
            if essai == 0:
                # Seconde chance : on renvoie au LLM la première erreur trouvée par Pydantic
                consigne += (
                    f"\n\nRéponse invalide : {err.errors()[0]['msg']}. "
                    "Corrige et réponds uniquement avec le JSON demandé."
                )
    raise ValueError("Le LLM n'a pas produit de JSON valide après deux essais")
```

Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
[À COLLER — par exemple :
{"machine": "presse 3", "symptome": "surchauffe", "urgence": 3, "temperature_c": 85.0}   (≈ 40 s, premier appel)
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}   (≈ 10 s)]
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

[À COMPLÉTER avec votre vraie sortie. Candidats probables : « la presse 3 chauffe, 85 °C, et vibre fort » → `symptome: "surchauffe"` seul, la vibration est perdue (le formulaire n'a qu'une case) ; « pompe P7 un peu chaude (62 degrés) mais tourne normalement » → `symptome: "surchauffe"` et `urgence: 2`, alors que le technicien dit que tout va bien ; « convoyeur 4 à l'arrêt complet » → `urgence: 2` au lieu de 3.] Pydantic vérifie la **forme** (types, valeurs permises, bornes), pas le **sens** : un JSON parfaitement valide peut décrire un incident faux.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

Meilleur hit@3 : **150 mots**. Un gros morceau a beaucoup plus de chances de contenir la phrase attendue, et il n'y a que 22 morceaux en tout : trois morceaux couvrent une bonne partie d'un document. Meilleur hit@1 : **30 mots**. Un petit morceau parle d'une seule idée, son vecteur est plus « net » et ressemble davantage à une question précise ; un morceau de 150 mots mélange plusieurs sujets et son vecteur est une moyenne floue. Mais un morceau de 30 mots peut couper la réponse en deux ou perdre le contexte (le nom de la machine dans la phrase précédente).

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    pas = taille - chevauchement          # chaque morceau commence `pas` mots après le précédent
    morceaux = []
    for debut in range(0, max(len(mots), 1), pas):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):   # le dernier mot est dans ce morceau : on s'arrête
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]       # le même modèle d'embedding que pour l'index
    scores = index.vecteurs @ q                 # tous les cosinus d'un coup (vecteurs de longueur 1)
    meilleurs = np.argsort(scores)[::-1][:k]    # argsort trie du plus petit au plus grand : on inverse
    return [
        {
            "source": index.morceaux[i]["source"],
            "texte": index.morceaux[i]["texte"],
            "score": round(float(scores[i]), 3),
        }
        for i in meilleurs
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

```
[À COLLER]
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 60, 15 (défaut) | 55 | [À MESURER] | [À MESURER] | [À MESURER] |
| 30, 10 | 118 | [À MESURER] | [À MESURER] | [À MESURER] |
| 150, 30 | 22 | [À MESURER] | [À MESURER] | [À MESURER] |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

[À COMPLÉTER à partir de la sortie de `evaluate` : la question ratée, puis `python -m maintai.rag.index --question "…"` pour voir le top 3.] Causes fréquentes : un autre document traite du même sujet avec les mêmes mots (notice et procédure de la même machine, rapport d'incident, note du fournisseur) ; la réponse est coupée entre deux morceaux ; le morceau ne contient pas le nom de la machine, resté dans le titre du document.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` (à compléter avec nos mesures du tableau ci-dessus).

## 5. Questions de compréhension

1. Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?
   Pour qu'on puisse lui donner n'importe quelle fonction « texte → texte » : Ollama en service, un faux LLM aux réponses connues dans les tests, un autre fournisseur demain. Les tests vérifient ainsi notre logique (validation, seconde chance, abandon) en quelques millisecondes et de façon reproductible. Sinon, chaque test appellerait Ollama : la machine de la CI ne l'a pas, les tests échoueraient (`ConnectError`) ou prendraient des minutes, avec des réponses qui changent.
2. Votre test `test_une_reponse_invalide_est_renvoyee_une_fois_avec_l_erreur` passe. Prouve-t-il que le vrai modèle corrige ses erreurs ?
   Non. Il prouve que **notre code** renvoie bien l'erreur au LLM et accepte la seconde réponse. Mais c'est le test qui a choisi la seconde réponse (valide). Que `qwen2.5:1.5b` corrige réellement son erreur ne se mesure qu'avec le vrai modèle, sur de vrais messages.
3. Pourquoi faut-il le même modèle d'embedding pour l'index et pour les questions ?
   Chaque modèle range le sens dans son propre espace : ses 1024 nombres n'ont pas la même signification que ceux d'un autre modèle (ni forcément la même taille). Comparer le vecteur d'une question calculé par un modèle à des vecteurs calculés par un autre revient à comparer des coordonnées de deux cartes différentes : le cosinus ne veut plus rien dire. Changer de modèle oblige à reconstruire l'index.
4. Un score de 0,40 entre une question et un morceau : est-ce une bonne correspondance ?
   Pas forcément : avec ce modèle, deux phrases sans rapport donnent déjà environ 0,38, et deux phrases proches environ 0,63. Un score n'a de sens que **comparé** aux autres scores de la même question (le classement), pas dans l'absolu. 0,40 est plutôt faible ; il faudrait voir l'écart avec le deuxième morceau.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :

Branche `tp8` · [À COMPLÉTER : commits, lien de la PR] · CI : [verte / rouge]

## 7. Ce qui reste flou

[À COMPLÉTER]
