# kapsi-ops — l'entreprise Kapsi by SmartCell pilotée par 52 agents

Ce projet Claude Code fait tourner le marketing, les ventes, le support, la facturation et les chiffres de **Kapsi by SmartCell** (SMARTCELLS TECHNOLOGY SARL, Tunisie). La session démarre avec l'agent **`ceo`** (voir `.claude/settings.json`) ; le fondateur, Wabeel, garde toutes les décisions finales.

## Organisation (52 agents, dans `.claude/agents/`)
- **Direction (5)** : `ceo` (agent principal), `cmo`, `cro`, `coo`, `cfo`.
- **Module 1 — AI CMO (13)** : marque, veille, personas, contenus, LinkedIn, réseaux, blog SEO, arabe, e-mailing, webinaires, cas clients, Hugging Face, analyse marketing.
- **Module 2 — AI CRO (12)** : prospects, qualification, prospection, relances, rendez-vous, démos, propositions, devis, objections, partenaires, appels d'offres, prévisions.
- **Module 3 — AI COO (11)** : tri et réponse support, base de connaissances, onboarding, déploiement, versions, tests, succès client, retours clients, délais (SLA), qualité interne ISO 9001.
- **Module 3 — AI CFO (11)** : factures, recouvrement, rapprochement, dépenses, fiscalité, devises, KPI, budget, trésorerie, économie unitaire, rapport financier.

Hiérarchie : `ceo` → dirigeants de module → spécialistes (l'outil Agent permet trois niveaux).

## Sources de vérité
- `context/` : société et offre, marchés et prix, concurrents, marque, personas, objections, base de connaissances, **règles** (`context/regles.md` s'applique à tous).
- `data/` : CRM, support, finance, marketing, opérations (CSV ; schéma dans `config/schema.json`).
- `config/societe.json` : coordonnées, banque, SWIFT/BIC, RIB, TVA par défaut.
- `reports/` : rapports produits par les agents ; `reports/priorites.md` tenu par le CEO.
- `outbox/` : **brouillons** destinés à l'extérieur, en attente de validation.

## Règles non négociables
1. Rien n'est envoyé, publié, payé, signé ni émis sans validation du fondateur (`/valider`).
2. Les chiffres viennent de `python3 scripts/kpi.py` ; les factures de `python3 scripts/invoice.py`.
3. Après toute modification de `data/` : `python3 scripts/check_data.py` doit afficher « Données valides. ».
4. Aucun fait inventé : sourcer ou écrire « À confirmer ».

## Commandes
`/ceo-brief` (revue du lundi) · `/campagne` · `/prospecter` · `/facture` · `/support` · `/chiffres` · `/valider`
