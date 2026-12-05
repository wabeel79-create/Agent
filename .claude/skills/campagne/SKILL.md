---
name: campagne
description: Lance une campagne marketing Kapsi (thème, marché, langue) avec le CMO et ses agents ; produit les contenus en brouillon dans outbox/marketing.
argument-hint: "<thème> [marché] [langue]"
---

Délègue au sous-agent `cmo` la campagne suivante : **$ARGUMENTS**

Le CMO doit : préciser l'objectif et le persona (`analyste-personas` si besoin) ; faire produire par ses agents un post LinkedIn, une publication Facebook, un e-mail et, si utile, un article de blog ; faire traduire par `localisateur-arabe` si le marché est arabophone ; faire relire le tout par `gardien-marque` ; ajouter les lignes au calendrier (`data/marketing/calendrier.csv`, statut « brouillon »).

Rends ensuite au fondateur la liste des brouillons créés dans `outbox/marketing/` et ce qu'il doit valider.
