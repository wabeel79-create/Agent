---
name: chiffres
description: Tableau de bord chiffré de Kapsi (MRR, facturation, encaissements, créances, pipeline, dépenses, support) calculé à partir des données, avec commentaire du CFO.
---

## Vérification des données
!`python3 scripts/check_data.py`

## Tableau de bord
!`python3 scripts/kpi.py`

Commente ces chiffres en 8 lignes au maximum, comme le ferait l'agent `cfo` : ce qui va bien, ce qui inquiète, les données manquantes à compléter, et la première action à faire. Ne calcule rien de tête : si un chiffre manque, dis quelle donnée renseigner.
