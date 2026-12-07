# Étude de conception — MaintAI

Groupe : EL BELLAOUI Amr, BENLAAMA Issam, ELBERRANI Salah, [4e membre] · Version : finale · Date : 07/12/2026 (brouillon du 26/10/2026)

## 1. Contexte et utilisateurs

Une usine veut anticiper les pannes de ses machines à partir de relevés de capteurs
(température, vibration, charge, heures de fonctionnement).

- **Utilisateur principal** : le responsable de l'équipe de maintenance de l'usine.
- Utilisateurs secondaires : les techniciens de maintenance (qui inspectent les machines
  signalées), le responsable de production (qui subit les arrêts de ligne).

## 2. Problème et décision

- **Décision que l'utilisateur prend avec le système** : choisir les machines à inspecter.
  Le système signale les relevés à risque de panne ; le responsable garde la décision finale.
- **Fréquence** : chaque matin.
- **Coût d'une erreur, et pour qui** :
  - **Panne manquée** (faux négatif) : une ligne de production arrêtée une journée.
    Coût pour l'usine et la production. C'est l'erreur la plus grave.
  - **Fausse alerte** (faux positif) : une heure d'inspection inutile. Coût pour l'équipe
    de maintenance. Trop de fausses alertes font perdre confiance dans le système.

## 3. Approche par sous-problème

| Sous-problème | Approche (règles / ML / DL / LLM / RAG) | Pourquoi pas une approche plus simple |
|---|---|---|
| Prédire si un relevé se termine par une panne | **ML** : classification binaire (régression logistique avec `class_weight="balanced"` retenue) | Des règles à seuils (« si vibration > X ») combinent mal quatre capteurs et doivent être réglées à la main. Pas de deep learning : 5 000 lignes et 4 variables, c'est trop peu et inutile. Pas de LLM : il n'y a pas de texte. |
| Classer les machines à inspecter en priorité | **Règles** : trier les machines signalées par probabilité de panne décroissante | Un simple tri suffit et reste compréhensible par l'équipe. |

## 4. Données

| Jeu de données | Source et licence | Volume | Données personnelles ? |
|---|---|---|---|
| `data/exemple_pannes.csv` | Données synthétiques fournies pour le cours ; usage pédagogique | 5 000 relevés, 5 colonnes, 17,6 % de pannes | **Non** : relevés de machines, aucune personne concernée |

Colonnes utiles :
- **Cible** : `failure` (1 = panne, 0 = pas de panne).
- **Variables d'entrée** : `temperature_c` (36 à 93 °C), `vibration_mm_s` (0 à 22 mm/s),
  `load_pct` (20 à 100 %), `runtime_hours` (0 à 30 000 h).

Point d'attention : les classes sont déséquilibrées (17,6 % de pannes seulement).

## 5. Métriques, baseline et critères d'acceptation

- **Baseline et son score** : toujours prédire « pas de panne » (classe majoritaire).
  Accuracy **0,824**, rappel **0** : elle ne détecte aucune panne.
- **Métrique principale, et pourquoi** : le **rappel** (part des pannes réelles détectées).
  Une panne manquée coûte une journée d'arrêt, une fausse alerte une heure d'inspection :
  on cherche d'abord à ne pas rater de panne. On suit aussi la précision, pour ne pas
  noyer l'équipe sous les fausses alertes. L'accuracy est trompeuse ici : la baseline
  atteint 82,4 % sans rien détecter.
- **Critère d'acceptation** : rappel **≥ 0,75** et précision **≥ 0,50**, mesurés sur le
  jeu de test (20 % des données, découpage aléatoire stratifié, graine 42, tenu à l'écart
  de l'entraînement).
- **Résultat obtenu** : régression logistique équilibrée, rappel **0,847** et précision
  **0,527**. Critère **atteint**, de justesse pour la précision.
- **Mise à jour (TP5, suivi MLflow)** : sur les données du projet, la régression logistique
  au **seuil 0,2** obtient un rappel de **0,838** et une précision de **0,543** : le critère
  reste atteint, avec un modèle plus simple à régler : le seuil est une option de
  l'entraînement (`--threshold`), enregistrée avec le modèle dans `model_info.json`. Voir l'ADR 004.

## 6. Architecture

Le brouillon prévoyait un traitement en lot chaque matin. L'architecture construite pendant
les TP1 à TP8 est un **service** qu'on interroge à la demande ; le lot du matin devient un
simple client de ce service.

```
 data/sensors.csv ──(DVC : reçu dans Git, fichier dans le stockage)
        │
        ▼
 python -m maintai.train ──► models/ (model.joblib, model_info.json) ──► run MLflow
        │                          │  (paramètres, data_md5, métriques, requirements.txt)
        │                          │  volume en lecture seule
        ▼                          ▼
 GitHub Actions (CI)        ┌─────────────── Docker Compose ────────────────┐
 ruff, pytest, docker build │ API FastAPI  :8000                            │
 tag v* ──► ghcr.io ───────►│  route (404) → clé X-API-Key (401)            │◄── page web :5500 (CORS)
                            │  → schéma Pydantic (422) → modèle (503) → 200 │◄── maintai-predict, curl, Java
                            │  /health (public) · /stats · logs/predictions │
                            │                                               │
                            │ Interface Streamlit :8501 ─► http://api:8000  │◄── responsable maintenance
                            └───────────────────────────────────────────────┘
                                       │
                                       ▼
                         python -m maintai.drift  (dérive des entrées)

 Ollama :11434 (local) : messages des techniciens → incident structuré ; recherche dans les notices
```

| Partie | Où elle tourne | Rôle |
|---|---|---|
| Données | `data/sensors.csv`, versionné par DVC | entraînement, référence de la dérive |
| Entraînement | `python -m maintai.train` (PC ou CI) | produit `models/` et un run MLflow |
| Suivi | `mlflow.db`, `mlflow ui` (port 5000) | comparer les réglages, retrouver modèle et données |
| API | conteneur Docker, port 8000 | prédiction protégée par clé ; `/health`, `/stats` |
| Interface | conteneur Docker, port 8501 (Streamlit) | données, prédiction pour le responsable |
| Page web | port 5500 | client léger (origine autorisée par CORS) |
| Commande | `maintai-predict` (wheel) | prédiction sans API, depuis un terminal |
| CI / livraison | GitHub Actions, image sur ghcr.io | tests à chaque push ; image publiée pour chaque tag `v*` |
| Surveillance | journal, `/stats`, `maintai.drift` | service, requêtes, dérive des données |
| LLM, recherche | Ollama en local, port 11434 | messages en texte libre, notices de l'atelier |

Le fonctionnement prévu au brouillon reste valable : **collecte** des relevés → **prévision**
(appel à `/v1/predict`) → **priorisation** par probabilité décroissante → **affichage** au
responsable, qui décide → **suivi** des pannes réelles (journal des prédictions) pour mesurer
le rappel et la précision et réentraîner.

## 7. Choix technologiques

| Outil | Contrainte à laquelle il répond | Ce qu'on a abandonné |
|---|---|---|
| scikit-learn, régression logistique | 4 variables, 5 000 relevés : modèle simple, explicable par ses coefficients, rappel ≥ 0,75 atteint | forêt aléatoire et gradient boosting : plus lourds et moins bons sur le rappel |
| FastAPI + Pydantic | plusieurs clients doivent appeler le modèle ; un seul schéma valide, documente (`/docs`) et type | Flask : validation et documentation à écrire à la main |
| Clé `X-API-Key` dans `.env` | seuls les programmes autorisés prédisent ; aucun secret dans le code ni dans Git | clé dans l'URL (fuite dans les journaux) ; pas d'autorisation fine (403) pour l'instant |
| Streamlit | l'équipe connaît Python, pas un framework JavaScript, et la démonstration doit être prête en une séance | une interface sur mesure, utilisable sur téléphone à l'atelier |
| Package (`pyproject.toml`, wheel) | installer MaintAI comme une bibliothèque, avec la commande `maintai-predict` | copier le dossier d'un PC à l'autre |
| MLflow | prouver quel réglage a donné quel résultat, sur quelles données | un tableau tenu à la main dans un document |
| DVC | versionner des fichiers de données trop lourds pour Git | mettre les CSV dans Git |
| Docker + Compose | faire tourner MaintAI à l'identique sur un serveur sans `.venv` | installation manuelle de six minutes sur chaque poste |
| GitHub Actions + ghcr.io | `main` toujours testé ; la version déployée est une version testée et nommée | Kubeflow, Azure ML : trop lourds et coûteux pour un modèle et une équipe de quatre |
| Ollama en local | les messages de l'usine restent sur le PC ; gratuit | une API de LLM payante, plus rapide mais qui envoie les textes à l'extérieur |

## 8. Risques, éthique, confidentialité

- **Pannes manquées** : avec un rappel de 0,84, environ une panne sur six passe inaperçue.
  MaintAI complète la maintenance préventive, il ne la remplace pas.
- **Fausses alertes** : environ une alerte sur deux est fausse (précision 0,54). Si l'équipe
  perd confiance, elle ignorera les alertes. Il faut suivre ce chiffre en conditions réelles
  et pouvoir remonter le seuil (`python -m maintai.train --threshold 0.25`, quelques secondes,
  sans changer le code).
- **Secrets** : la clé API est dans `.env`, exclu de Git et de l'image Docker ; une clé
  commitée par erreur doit être changée. La CI publie l'image avec un jeton temporaire
  (`GITHUB_TOKEN`), jamais écrit dans un fichier.
- **Évolution dans le temps** : nouvelles machines, vieillissement, capteur déréglé. Le journal
  des prédictions et `maintai.drift` signalent quand les relevés ne ressemblent plus à
  l'entraînement ; on réentraîne alors sur des données versionnées (DVC), et on garde la trace
  du nouveau modèle (MLflow).
- **Version en service** : seule une image testée (tag `v*`) est déployée ; on revient à la
  précédente en changeant une ligne du `.env`.
- **Confidentialité** : les relevés ne concernent que des machines. Les messages des
  techniciens (TP8) peuvent contenir des noms : le LLM tourne en local pour qu'ils ne quittent
  pas l'usine.
- **Décision humaine** : MaintAI donne une probabilité et une alerte ; le responsable de
  maintenance décide des inspections. Un incident extrait par le LLM peut être valide mais
  faux : il doit être relu.
- **Éthique** : le système ne doit pas servir à évaluer les techniciens. Les documents donnés
  au LLM doivent être validés (un document piégé peut contenir des instructions).

## 9. Limites et hors périmètre

**Limites**
- Données synthétiques : les performances sur de vrais capteurs (bruit, valeurs manquantes)
  restent à mesurer.
- Évaluation sur un seul découpage aléatoire ; le seuil 0,2 a été choisi sur le jeu de test,
  il faudrait le régler sur un jeu de validation.
- La dérive ne compare que des moyennes, sur tout le journal ; une fenêtre récente serait plus
  sensible.
- Pas de réentraînement automatique : un humain relance `maintai.train`.
- Une seule clé partagée par tous les clients : ni droits différents, ni révocation par client.
- Le LLM ne garde qu'un symptôme par incident et se trompe parfois sur l'urgence.

**Hors périmètre**
- Diagnostiquer la cause de la panne ou la pièce défaillante.
- Planifier automatiquement les interventions.
- Prédire la date exacte de la panne (durée de vie restante).
- Piloter ou arrêter les machines.
