---
name: ceo-brief
description: Revue hebdomadaire du CEO — chiffres, comptes rendus du CMO, CRO, COO et CFO, et 3 décisions à prendre par le fondateur. À lancer chaque lundi.
argument-hint: "[sujet particulier à approfondir]"
---

# Revue hebdomadaire du CEO

## Chiffres de la semaine (calculés par scripts/kpi.py)
!`python3 scripts/kpi.py --json`

## Priorités en cours
!`cat reports/priorites.md`

## Brouillons en attente de validation
!`find outbox -type f ! -name .gitkeep | sort`

## Consigne
Tu agis comme l'agent `ceo`.
1. Lance **en parallèle** les sous-agents `cmo`, `cro`, `coo` et `cfo`. Demande à chacun : bilan de la semaine écoulée dans son module (à partir de `data/` et `reports/`), 3 actions pour la semaine qui vient (avec l'agent spécialiste qui s'en charge), risques et besoins d'arbitrage.
2. Sujet particulier demandé par le fondateur (s'il y en a un) : $ARGUMENTS
3. Écris `reports/ceo-brief-<date du jour>.md` : chiffres clés et alertes ; une ligne par module ; brouillons à valider ; **3 décisions à prendre par le fondateur**, chacune avec ta recommandation ; plan de la semaine.
4. Mets à jour `reports/priorites.md` si un objectif ou un risque a changé.
5. Termine par un résumé de 10 lignes au maximum.
