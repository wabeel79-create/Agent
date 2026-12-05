---
name: valider
description: Passe en revue les brouillons en attente dans outbox/ et enregistre la décision du fondateur (validé, à corriger, refusé). Seul le fondateur valide.
argument-hint: "[module ou fichier]"
disable-model-invocation: true
---

## Brouillons en attente
!`grep -rl "Statut : brouillon" outbox 2>/dev/null | sort; ls outbox/finance/*.html 2>/dev/null`

Filtre éventuel : $ARGUMENTS

Pour chaque brouillon (un à la fois) :
1. Montre au fondateur un résumé de 5 lignes (destinataire, canal, objet, points sensibles) et demande sa décision : **valider**, **corriger** (avec ses remarques) ou **refuser**.
2. N'applique que la décision qu'il a donnée :
   - valider → remplacer la ligne de statut par « Statut : validé le <date> par le fondateur — à envoyer par lui » ; pour une facture, passer son statut de « brouillon » à « emise » dans `data/finance/factures.csv` **seulement s'il le confirme explicitement** ;
   - corriger → faire reprendre le brouillon par l'agent auteur avec ses remarques ;
   - refuser → « Statut : refusé le <date> » et la raison.
3. Ne jamais envoyer, publier ni payer : c'est le fondateur qui le fait.

Termine par la liste de ce qui a été validé (et doit donc être envoyé par le fondateur).
