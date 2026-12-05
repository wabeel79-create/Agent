# Kapsi Ops 2.5 — Guide du centre des opérations

Kapsi Ops (menu **Kapsi Ops**) supervise les **52 agents** de Kapsi-Q et le travail de tout le cabinet.

## 1. Les 5 équipes
| Équipe | Agents | Travaille sur |
|---|---|---|
| Mise en place ISO | 8 : Chef de mission, Analyste des preuves, Responsable qualité, Pilote du système, Auditeur interne, Formateur, Actions correctives, Pré-certification | Un client et une norme (voir `GUIDE_AGENTS.md`) |
| Experts normes | 8 : un expert par norme (ISO 9001, 14001, 45001, 21001, 27001, 50001, 22000, 42001) | Un client, toujours sur la norme de l'expert |
| Campus et SMOE | 11 : 7 agents Campus et 4 agents SMOE | Un établissement ISO 21001 (voir `GUIDE_CAMPUS.md`) |
| Pilotes IA | 11 : un pilote par processus du SMOE et « Pilotes IA » qui les fait tous passer | Un établissement ISO 21001 |
| Opérations du cabinet | 14 (ci-dessous) | Tout le cabinet |

## 2. Les agents d'opérations du cabinet
| Agent | Ce qu'il produit |
|---|---|
| Superviseur Ops | Fait passer les 13 agents suivants ; une tournée = 13 documents à valider |
| Analyste portefeuille | Indice de préparation de chaque projet, risque (faible, moyen, élevé), projets à arbitrer |
| Gardien des cycles de certification | Prochaine échéance de chaque client certifié : surveillance à 12 et 24 mois, renouvellement à 36 mois (dates indicatives) |
| Planificateur des audits | Audits des 60 prochains jours, conflits d'un auditeur affecté deux fois le même jour, projets sans audit interne |
| Relanceur | Actions et formations en retard, regroupées par responsable |
| Contrôleur documentaire | Taux de validation, documents en attente par client et depuis plus de 14 jours |
| Gestionnaire de charge | Reste à faire en jours-consultant (1,5 j par tâche de feuille de route) et mois de carnet selon la capacité réglée |
| Veille normative | Révisions et transitions (ISO 9001:2026, ISO 21001:2025, ISO 27001:2022, ISO 14001, amendement climat 2024) et clients concernés |
| Contrôleur de la flotte | Exécutions, réussite, échecs et durée de chaque agent sur 30 jours, agents non utilisés |
| Délégué sécurité et données | Moteur d'IA en ligne ou local, jeton d'accès, dossiers autorisés, taille de la base |
| Hygiène des données | Clients sans projet, projets sans diagnostic, doublons probables, exécutions bloquées |
| Chargé d'affaires | Pistes commerciales : système intégré QSE, ISO 42001, ISO 50001, audits à blanc, préparation des surveillances |
| Centre d'alertes | Toutes les alertes du cabinet consolidées, avec qui relancer |
| Rapport hebdomadaire | Chiffres clés de la semaine pour la réunion du cabinet |

## 3. Utiliser Kapsi Ops
- **Vue d'ensemble** : indicateurs de la flotte, exécutions sur 14 jours, activité des équipes, bouton **Lancer le Superviseur Ops**.
- **Les 52 agents** : recherchez un agent, filtrez par équipe, choisissez le client et la norme puis **Lancer**. Les agents d'opérations se lancent sans client.
- **Alertes** : liste en direct, filtrable par domaine ; un échec d'agent ouvre son journal.
- **Exécutions** : les 150 dernières exécutions de tous les agents.
- **Réglages** : nom du cabinet (en-tête des documents Ops), passage automatique (chaque jour ou chaque lundi à 7 h, poste hôte allumé), capacité en jours-consultant par mois.

## 4. Mandat
- Les agents Ops **lisent** tout le cabinet et **préparent** des documents au statut « À valider ».
- Ils ne changent aucun statut saisi par une personne, ne suppriment rien, ne valident aucun document et ne délivrent aucun certificat.
- Seuls les experts normes ouvrent des actions (statut « Ouverte », une seule par exigence non conforme).
- Les dates des cycles de certification sont indicatives : l'organisme certificateur fixe les dates officielles.
