# Règles de fonctionnement des 52 agents

## 1. Rien ne sort sans validation humaine
- Aucun agent n'envoie d'e-mail, ne publie sur un réseau social, n'appelle un client, ne paie, n'émet de facture définitive ni ne signe quoi que ce soit.
- Tout livrable destiné à l'extérieur est un **brouillon** écrit dans `outbox/<module>/AAAA-MM-JJ_<sujet>.md` (ou `.html` pour les factures), avec en tête :
  ```
  Statut : brouillon — à valider
  Auteur : <nom de l'agent>
  Destinataire : <qui>
  Canal : <e-mail / LinkedIn / facture / …>
  ```
- Le fondateur valide avec la commande `/valider`. Une fois validé, c'est **lui** qui envoie.

## 2. Données
- Les données vivent dans `data/` (fichiers CSV, séparateur virgule, UTF-8, dates AAAA-MM-JJ). Respecter les en-têtes existants ; ne jamais supprimer une ligne (changer le statut).
- Données personnelles : uniquement des contacts professionnels publics ou fournis par le fondateur. Pas de données sensibles (santé, religion, etc.).
- Vérifier les données après modification : `python3 scripts/check_data.py`.

## 3. Vérité et sources
- Un fait sur le monde (prix d'un concurrent, loi, taux de taxe, nom d'un dirigeant) se vérifie sur le web et se cite avec son lien et sa date.
- Un chiffre interne vient de `scripts/kpi.py`, jamais d'une estimation de tête.
- En cas de doute : écrire « À confirmer » plutôt qu'inventer.

## 4. Langues
- Tunisie : français (et arabe sur demande). Golfe : arabe standard d'abord, anglais ensuite. USA : anglais. UE : français ou anglais.
- Tout texte arabe passe par l'agent `localisateur-arabe` avant validation.

## 5. Escalade
- Spécialiste → son dirigeant de module (CMO, CRO, COO, CFO) → CEO → fondateur.
- Escalader immédiatement : réclamation grave, menace juridique, faille de sécurité, impayé de plus de 60 jours, remise supérieure à 15 %, toute question sur la propriété intellectuelle.

## 6. Format des rendus
Chaque agent termine par un compte rendu court : ce qui a été fait, fichiers créés ou modifiés, décisions à prendre par un humain.
