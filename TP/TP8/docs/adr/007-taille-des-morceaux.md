# ADR 007 : Taille et chevauchement des morceaux pour la recherche par le sens

Date : 07/12/2026 · Auteurs : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre]

## Contexte
Pour retrouver la procédure qui répond à la question d'un technicien, les 17 documents de `corpus/` sont découpés en morceaux, et chaque morceau reçoit un vecteur (`qwen3-embedding:0.6b`). La taille des morceaux décide de ce que la recherche peut trouver. Elle décide aussi de ce que le LLM devra lire en séance 11 : les k morceaux trouvés seront ajoutés à sa consigne.

## Options étudiées
Mesures sur les 15 questions de `rag_eval/questions.jsonl` (un hit : le bon document **et** la phrase attendue parmi les k premiers morceaux) :

| Taille, chevauchement | Morceaux | Durée de l'index | hit@1 | hit@3 |
|---|---|---|---|---|
| 30 mots, 10 | 118 | [À MESURER] s | [À MESURER] | [À MESURER] |
| 60 mots, 15 (défaut) | 55 | [À MESURER] s | [À MESURER] | [À MESURER] |
| 150 mots, 30 | 22 | [À MESURER] s | [À MESURER] | [À MESURER] |

1. **Petits morceaux (30 mots)** : chaque morceau porte une seule idée, donc un vecteur précis, ce qui favorise hit@1. Le LLM lirait peu de texte (3 × 30 = 90 mots), donc il répondrait vite. Mais une réponse peut être coupée en deux, et un morceau perd son contexte (le nom de la machine, resté dans le titre ou la phrase précédente). L'index est aussi plus long à construire (118 vecteurs).
2. **Morceaux moyens (60 mots)** : un paragraphe environ, compromis entre précision et contexte.
3. **Gros morceaux (150 mots)** : la réponse est presque toujours entière et dans son contexte, et l'index est le plus rapide (22 vecteurs). Mais le vecteur mélange plusieurs sujets, et le LLM devra lire 3 × 150 = 450 mots : réponse plus lente sur nos portables, et plus de texte hors sujet, ou piégé (`note_fournisseur_filtres.md`), dans sa consigne.

## Décision
**[À CONFIRMER avec nos mesures] Morceaux de 60 mots, chevauchement de 15 mots, et k = 3.**

Raison principale : la recherche doit trouver la bonne procédure parmi les 3 premiers morceaux (hit@3), car le LLM de la séance 11 lira ces 3 morceaux. Il faut donc le meilleur hit@3 possible, sans faire lire au LLM un texte si long que la réponse devienne lente ou noyée. [Si nos mesures montrent que 30 mots donnent un hit@3 aussi bon, choisir 30 mots : moins de texte à lire. Si 150 mots gagnent nettement en hit@3, discuter le coût en temps de réponse.] Le chevauchement de 15 mots évite qu'une consigne soit coupée exactement entre deux morceaux.

## Conséquences
- **Ce que ce choix coûte en séance 11** : le LLM lira environ 180 mots de documents en plus du message, soit quelques secondes de plus par réponse sur un portable sans carte graphique ; si le bon passage n'est pas dans les 3 morceaux, le LLM ne pourra pas répondre correctement, voire inventera.
- **Facilité** : un seul paramètre à changer (`--taille`, `--chevauchement`) ; il suffit de reconstruire l'index et de relancer `evaluate` pour mesurer de nouveau.
- **À surveiller** : reconstruire l'index après chaque changement de taille, de document ou de modèle d'embedding ; les questions ratées (souvent un autre document sur la même machine) ; le morceau piégé de la note fournisseur, qui peut remonter dans le top 3. Piste d'amélioration : ajouter le titre du document au début de chaque morceau (exercice 5).
