# kapsi-ops — 52 agents IA pour faire tourner Kapsi by SmartCell

Projet **Claude Code** : un CEO IA, 4 directeurs IA (CMO, CRO, COO, CFO) et 47 agents spécialistes gèrent le marketing, les ventes, le support, les factures et les chiffres de Kapsi. Le fondateur valide tout ce qui sort.

```mermaid
flowchart TD
    F[Fondateur — valide tout] --> CEO[AI CEO<br>agent principal]
    CEO --> CMO[Module 1 — AI CMO<br>13 agents marketing]
    CEO --> CRO[Module 2 — AI CRO<br>12 agents ventes]
    CEO --> COO[Module 3 — AI COO<br>11 agents opérations et support]
    CEO --> CFO[Module 3 — AI CFO<br>11 agents factures et chiffres]
    CMO & CRO & COO & CFO --> OUT[(outbox/ : brouillons à valider)]
    CMO & CRO & COO & CFO <--> DATA[(data/ : CRM, tickets, factures, paiements)]
```

## Installation
1. Installer Claude Code : https://code.claude.com/docs/en/overview
2. Récupérer le projet et lancer le CEO :
   ```
   git clone -b kapsi-ops https://github.com/wabeel79-create/agent kapsi-ops
   cd kapsi-ops
   claude
   ```
   (ou, sur le web : Claude Code, dépôt wabeel79-create/agent, branche `kapsi-ops`). La session démarre directement avec l'**AI CEO** (`.claude/settings.json`).
3. Compléter `config/societe.json` : banque, **code SWIFT/BIC**, RIB/IBAN, matricule fiscal. Tant que ces champs sont vides, les factures les surlignent et le tableau de bord le rappelle.
4. Python 3.10 ou plus (aucune dépendance pour les scripts ; `pytest` et `pyyaml` pour les tests).

## Utilisation au quotidien
| Commande | Effet |
| --- | --- |
| `/ceo-brief` | Revue du lundi : chiffres, bilan des 4 modules, 3 décisions pour le fondateur |
| `/campagne transition ISO 9001:2026 Arabie saoudite arabe` | Campagne marketing complète en brouillons |
| `/prospecter cabinets ISO Tunisie 20` | Prospects qualifiés dans le CRM + messages personnalisés |
| `/facture C001 "Licence annuelle Kapsi-Q on-premise\|1\|6000" TND` | Facture brouillon HTML (imprimable en PDF) |
| `/support "<message du client>"` | Ticket, priorité, réponse dans la langue du client |
| `/chiffres` | Tableau de bord : MRR, facturation, encaissements, créances, pipeline, support |
| `/valider` | Le fondateur valide, fait corriger ou refuse chaque brouillon |

On peut aussi parler normalement au CEO (« prépare le rendez-vous BIMCOT de jeudi ») ou appeler un agent précis : « utilise l'agent constructeur-devis pour… ».

## Les 52 agents
- **Direction (5)** : ceo, cmo, cro, coo, cfo — `.claude/agents/0-direction/`
- **Module 1 — AI CMO (13)** : gardien-marque, veille-concurrentielle, analyste-personas, strategiste-contenu, redacteur-linkedin, redacteur-reseaux-sociaux, redacteur-blog-seo, localisateur-arabe, redacteur-emailing, organisateur-webinaires, redacteur-cas-clients, vitrine-hugging-face, analyste-marketing
- **Module 2 — AI CRO (12)** : chercheur-prospects, qualificateur-leads, redacteur-prospection, sequenceur-relances, preparateur-rendez-vous, constructeur-demo, redacteur-propositions, constructeur-devis, gestionnaire-objections, gestionnaire-partenaires, analyste-appels-offres, previsionniste-pipeline
- **Module 3 — AI COO (11)** : tri-support, repondeur-support, redacteur-base-connaissances, responsable-onboarding, ingenieur-deploiement, gestionnaire-versions, testeur-qualite, responsable-succes-client, analyste-retours-clients, moniteur-sla, responsable-qualite-interne
- **Module 3 — AI CFO (11)** : generateur-factures, agent-recouvrement, rapprochement-paiements, suivi-depenses, conseiller-fiscal, tresorerie-devises, analyste-kpi, planificateur-budget, prevision-tresorerie, economie-unitaire, rapporteur-financier

Modèles : CEO sur Opus ; directeurs et rédacteurs sur Sonnet ; tri du support, délais et dépenses sur Haiku (tâches simples, moins coûteuses). Modifiable dans l'en-tête de chaque agent (`model:`).

## Revue automatique du lundi
Une tâche planifiée Claude exécute `/ceo-brief` chaque lundi matin sur cette branche : elle écrit `reports/ceo-brief-AAAA-MM-JJ.md`, le pousse sur la branche `kapsi-ops` et envoie un résumé au fondateur. Elle ne prépare que des brouillons ; rien n'est envoyé à l'extérieur.

## Garde-fous
- Aucun agent n'envoie, ne publie, ne paie ni n'émet : tout passe par `outbox/` et `/valider`.
- Réseau sortant par le shell bloqué (`curl`, `wget`, `ssh`), pas de `git push` ; les agents de recherche utilisent seulement la recherche web de Claude Code.
- Chiffres calculés par `scripts/kpi.py`, jamais estimés ; factures numérotées par `scripts/invoice.py`.
- Interdits de communication (chiffres non mesurés, « certifié ISO », brevet non déposé…) dans `context/societe.md`, contrôlés par l'agent `gardien-marque`.

## Structure
```
.claude/agents/     52 agents (frontmatter Claude Code : name, description, tools, model)
.claude/skills/     7 commandes « / »
.claude/settings.json  démarrage en CEO + permissions
context/            mémoire de l'entreprise (société, prix, marchés, concurrents, marque, règles…)
data/               CRM, support, finance, marketing, opérations (CSV)
config/             societe.json (coordonnées, SWIFT), schema.json
scripts/            kpi.py, invoice.py, check_data.py
outbox/             brouillons à valider ; reports/ rapports des agents
tests/              python3 -m pytest -q
```

## Limites
- Les agents travaillent avec les outils de Claude Code (fichiers, recherche web). Pour qu'ils lisent vos e-mails, votre calendrier ou publient sur LinkedIn, il faut connecter des serveurs MCP — à ajouter plus tard, avec validation humaine maintenue.
- Les questions fiscales (TVA tunisienne à l'export, retenue saoudienne) sont préparées par `conseiller-fiscal` mais doivent être confirmées par votre expert-comptable.
- Le coût dépend du nombre d'agents lancés : une revue `/ceo-brief` lance 4 directeurs qui peuvent eux-mêmes lancer des spécialistes.
