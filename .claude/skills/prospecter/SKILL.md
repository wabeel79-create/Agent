---
name: prospecter
description: Campagne de prospection avec le CRO — recherche de prospects, qualification, messages personnalisés en brouillon. Ex. /prospecter cabinets ISO Arabie saoudite 15
argument-hint: "<cible> <pays> [nombre]"
---

Délègue au sous-agent `cro` la prospection suivante : **$ARGUMENTS** (20 prospects si aucun nombre n'est donné).

Le CRO doit enchaîner : `chercheur-prospects` (comptes et contacts publics dans le CRM, sans doublon) → `qualificateur-leads` (note de 0 à 100, opportunités pour les notes de 60 ou plus) → `redacteur-prospection` (message personnalisé pour chaque prospect qualifié, dans la langue du marché) → `localisateur-arabe` pour l'arabe → `gardien-marque`.

Puis : `python3 scripts/check_data.py` doit afficher « Données valides. ». Rends au fondateur le nombre de prospects ajoutés, la liste des meilleurs et les brouillons à valider dans `outbox/sales/`.
