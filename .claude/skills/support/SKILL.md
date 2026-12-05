---
name: support
description: Traite une demande de support client — tri, ticket, réponse en brouillon dans la langue du client, avec le COO.
argument-hint: "<message du client ou numéro de ticket>"
---

Demande de support à traiter : **$ARGUMENTS**

1. Sous-agent `tri-support` : identifier le client, la langue, la catégorie et la priorité ; créer ou retrouver le ticket dans `data/support/tickets.csv`.
2. Priorité P1 : prévenir immédiatement le fondateur (en tête de ta réponse) et faire intervenir le sous-agent `coo`.
3. Sous-agent `repondeur-support` : rédiger la réponse dans `outbox/support/`.
4. Si la question est nouvelle : sous-agent `redacteur-base-connaissances` pour l'ajouter à la base.

Rends le numéro du ticket, la priorité et le chemin de la réponse à valider.
