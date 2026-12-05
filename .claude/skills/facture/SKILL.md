---
name: facture
description: Prépare une facture brouillon (HTML imprimable + ligne dans data/finance/factures.csv) avec l'agent generateur-factures. Ex. /facture C001 "Licence annuelle Kapsi-Q|1|6000" TND
argument-hint: "<compte ou client> <désignation|quantité|prix> [devise]"
disable-model-invocation: true
---

Délègue au sous-agent `generateur-factures` la facture suivante : **$ARGUMENTS**

Il doit utiliser exclusivement `python3 scripts/invoice.py` (d'abord avec `--dry-run` pour vérifier le calcul), puis créer le brouillon. Pays hors Tunisie : TVA selon `config/societe.json` et mention export ; Arabie saoudite et licence : `--retenue 15`.

Montre ensuite au fondateur : numéro, client, totaux, chemin du brouillon, et les champs « À compléter » éventuels (banque, SWIFT/BIC, RIB, matricule fiscal). La facture reste « brouillon » jusqu'à `/valider`.
