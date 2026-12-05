# Notes de version

## 2.7.0 — 5 décembre 2026 · Version complète de test (BIMCOT)
- Réunit Kapsi Ops 2.5 (52 agents, centre des opérations) et la revue documentaire 2.6 (FR / AR).
- **Mode test** : `demarrer_test.bat` (Windows) ou `./demarrer_test.sh` ouvre une base séparée (`data/kapsi_test.db`) déjà remplie avec les 28 entreprises de démonstration, sur le port 8001, sans toucher à la base de production.

## 2.6.0 — 5 décembre 2026 · Revue documentaire (FR / AR)
- **Nouveau menu Revue documentaire** : envoyer un document du client (Word, PDF, Excel, PowerPoint, texte), coller un texte, ou analyser un fichier d'un dossier autorisé (API `path`).
- **Écarts clause par clause, avec citation exacte** des passages qui traitent chaque exigence (statut Traitée / Partielle / Non traitée) et une action proposée pour chaque écart.
- **Deux périmètres**, détectés automatiquement : document unitaire (contrôle des 10 rubriques d'une procédure : identification, approbation, objet, domaine, références, définitions, responsabilités, déroulement, enregistrements, indicateurs) ou système complet (taux de couverture des exigences).
- **Transition ISO 9001:2026** : climat, culture qualité et éthique, opportunités séparées des risques, gestion du changement, sensibilisation.
- **Arabe** : lecture des documents en arabe (normalisation des formes de l'alif, de la ta marbuta et des voyelles) et **rapport en arabe**, affiché et exporté en Word de droite à gauche.
- Option **« Ouvrir une action corrective pour chaque écart »**, sans doublon tant qu'une action est ouverte sur la même clause.
- Fonctionne sans IA et sans Internet ; si un modèle est connecté (Ollama, DeepSeek…), il propose une rédaction pour les 5 premiers écarts.
- Indices de détection dans `app/knowledge/doc_review.json` (rédigés par SmartCell, sans reproduire le texte des normes) ; les intitulés arabes des clauses sont des intitulés de travail, à aligner sur la version arabe officielle d'ISO 9001.
- Endpoint : `POST /api/clients/{id}/review`. 5 nouveaux tests (56 au total).

## 2.5.0 — 5 décembre 2026 · Kapsi Ops (52 agents)
- **Menu Kapsi Ops** : centre des opérations de toute la flotte d'agents, désormais **52 agents en 5 équipes** (Mise en place ISO 8, Experts normes 8, Campus et SMOE 11, Pilotes IA 11, Opérations du cabinet 14).
- **Vue d'ensemble** : agents en service, exécutions sur 30 jours, taux de réussite, exécutions en cours, alertes prioritaires, documents à valider, graphique des exécutions sur 14 jours, activité par équipe.
- **Les 52 agents** : catalogue filtrable (recherche, équipe), statistiques par agent (exécutions, réussite, échecs), lancement direct sur un client ou sur tout le cabinet.
- **8 experts normes** (ISO 9001, 14001, 45001, 21001, 27001, 50001, 22000, 42001) : note d'expertise sur les exigences propres à la norme, documents clés présents ou à produire, points de vigilance ; ouverture d'actions sur les exigences non conformes (sans doublon). Chaque expert travaille toujours sur sa propre norme.
- **14 agents d'opérations du cabinet** : Superviseur Ops (fait passer les 13 autres), Analyste portefeuille, Gardien des cycles de certification (surveillances à 12 et 24 mois, renouvellement à 36 mois), Planificateur des audits (conflits d'auditeurs), Relanceur, Contrôleur documentaire, Gestionnaire de charge, Veille normative, Contrôleur de la flotte, Délégué sécurité et données, Hygiène des données, Chargé d'affaires, Centre d'alertes, Rapport hebdomadaire.
- **Alertes consolidées** : actions échues, documents en attente de validation depuis plus de 14 jours, alertes des pilotes IA, échecs d'agents, échéances de certification, audits des 14 prochains jours.
- **Mandat Ops** : lecture de tout le cabinet et documents « À valider » ; aucun statut modifié, aucune suppression, aucune validation. Passage automatique du Superviseur Ops chaque jour ou chaque lundi à 7 h (Kapsi Ops → Réglages).

## 2.4.0 — 3 décembre 2026 · ISO 21001:2025
- Référentiel ISO 21001 mis à jour vers l'**édition 2025** (2e édition, juillet 2025), qui remplace l'édition 2018 et son amendement climat de 2024.
- Nouvelles exigences dans le diagnostic : 5.1.3 besoins spécifiques, 8.5.5 protection et transparence des données des apprenants, 8.7 éléments de sortie éducatifs non conformes ; 8.5 complété sur l'évaluation des apprentissages.
- Nouveau livrable **Plan de transition ISO 21001:2018 → 2025** (générateur, agent Responsable qualité, agent Rédacteur des fiches processus), avec ses sources.
- Transition : trois ans selon les organismes de certification (certificats 2018 valables jusqu'au 30 juin 2028 selon SQS) ; à confirmer avec l'organisme de certification de l'établissement.

## 2.3.0 — 27 novembre 2026 · Pilotes IA
- **Un pilote IA par processus** (10) : Stratégie, Amélioration, Pédagogie, Stages, Examens, Scolarité, Compétences, Services généraux, Vie universitaire, Finances (Campus → Pilotes IA).
- Chacun a une mission, une liste de surveillance, une routine et des règles d'escalade ; il calcule la **santé du processus** (0-100), envoie ses **alertes au pilote humain nommé** et ouvre une action sur chaque indicateur sous la cible (sans doublon).
- **Mandat limité** : lire, relancer, ouvrir une action, préparer, alerter. Jamais : changer un statut saisi par une personne, clôturer une action ou une NC, valider un document, modifier une cible.
- **Passage automatique** chaque jour ou chaque lundi à 7 h, tant que le poste hôte est allumé.
- Le pilote humain de chaque processus se nomme à l'écran (ISO 21001, 5.3).

## 2.2.0 — 26 novembre 2026 · SMOE complet (ISO 21001)
- **Les 9 autres processus du SMOE** sont opérationnels (Campus → Processus SMOE) : DIR Pilotage et stratégie, PAC Amélioration continue, PED-04 Pédagogie, GSP-05 Stages et PFE, EXD-06 Examens et délibérations, GSA-07 Scolarité, GRH-08 Ressources humaines, GVU-10 Vie universitaire, GAF-11 Finances et achats.
- Pour chacun : fiche (finalité, pilote, entrées, sorties, activités, exigences ISO 21001), registres avec statuts et délais, indicateurs **calculés automatiquement** sur les registres (35 indicateurs au total avec les 8 du GSG).
- **Guichet étendu** : attestations et relevés de notes, conventions de stage, réclamations sur les notes, demandes d'activité de club, avec suivi par ticket.
- **4 nouveaux agents** : Pilote SMOE, Rédacteur des fiches processus, Revue des processus (actions ouvertes sur les écarts), Revue de direction (éléments d'entrée ISO 21001, 9.3.2).
- Registres, codes de formulaires et cibles des processus autres que GSG : **proposés, à valider par les pilotes** (le dossier de l'ISI ne décrivait que le GSG).

## 2.1.0 — 26 novembre 2026 · Kapsi Campus (ISO 21001)
- **Menu Campus** : gestion opérationnelle d'un établissement d'enseignement, construite sur le processus Services généraux (GSG) de l'ISI.
- **Guichet numérique** (`/guichet`, QR code + code d'accès) : tirage (48 h minimum imposées), intervention, informatique, véhicule, salle, vidéoprojecteur, fournitures, stylos, clé, nettoyage, archives, réclamations ; ticket de suivi et accusé de réception avec avis.
- **Demandes** en colonnes par statut, **équipements** avec fiches de vie (pannes, arrêts, coûts), **plannings** GSG-PL-01 à 06, **courrier** (RG-01 à 03) et **appels** (RG-04), **réclamations** (délai 7 jours), **inventaires d'archive**.
- **19 indicateurs** sur 10 processus : les 8 indicateurs GSG calculés automatiquement avec les formules de la fiche GSG-PP ; les autres saisis par les pilotes ; cibles modifiables.
- **7 agents Campus** : Pilote Campus, Répartiteur des demandes, Planificateur de maintenance, Gestionnaire des réclamations, Analyste satisfaction, Tableau de bord (GSG-TAB-02), Rapport annuel.
- Démo : l'université NovaTech reçoit 7 mois d'activité simulée ; bouton « Charger la démonstration » pour tout établissement.

## 2.0.0 — 23 novembre 2026
- **Arbre des agents** : vue « arbre de compétences » par client et par norme (verrouillé, disponible, acquis, maîtrisé), lancement d'un agent au clic ; le nœud Certification reste réservé à l'organisme accrédité.
- **Carte ISO gratuite** (`docs/marketing/carte_iso.html`) : page publique de 6 questions pour attirer des prospects.
- **Agents** : Chef de mission, Analyste des preuves, Responsable qualité, Formateur, Auditeur interne, Actions correctives, Pilote du système, Pré-certification.
- **Documents et Drive** : indexation plein texte des dossiers du poste hôte (Word, Excel, PowerPoint, PDF), recherche, sorties Word rangées par client et par norme.
- **Procédures types** par norme (système commun + 9001, 14001, 45001, 27001, 22000, 21001, 50001, 42001) et 12 modules de formation.
- **Actions correctives** et **formations** suivies par client ; **validation** des documents (statut, validateur, date).
- **Indice de préparation à la certification** avec alertes.
- Audit de type « interne » ; tableau de bord enrichi (documents à valider, actions ouvertes).
- **Démo : 28 entreprises** (14 nouvelles : pharmacie, cimenterie, laiterie, aéronautique, BTP, eau minérale, port, université, cartonnerie, centre d'appels, photovoltaïque, tannerie, minoterie, assurance), avec le travail des agents déjà effectué (documents produits et en partie validés, actions, formations, indice de préparation de 23 à 77/100). Chargement : `charger_demo.bat`.
- Nouvelle dépendance : `pypdf`. Base de données migrée automatiquement.
