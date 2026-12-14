Statut : brouillon — à valider
Auteur : coo (pour ingenieur-deploiement)
Destinataire : Dr. Yassine Manai (CTO), à compléter ; puis le fondateur, pour validation
Canal : document interne (à transmettre au CTO par le fondateur). Usage externe seulement après validation.

---

# Kapsi-Q v2.5 : fiche des prérequis et de l'installation on-premise (à compléter par le CTO)

But : disposer d'une seule source validée avant toute réponse à BIMCOT. Elle complète le questionnaire client (`outbox/support/2026-12-07_questionnaire-preinstallation-bimcot.md`) sans le remplacer.
Seuls faits déjà sourcés (`context/base-connaissances.md`) : installation sur le serveur du client, Docker, Windows ou Linux, fonctionnement sans Internet ; IA connectée facultative (Ollama local, DeepSeek…).
Toutes les autres valeurs : **À confirmer (CTO)**. Aucune ne doit être communiquée au client avant d'avoir été remplie et validée.

## 1. Serveur
| Élément | Valeur |
| --- | --- |
| Systèmes et versions pris en charge (Windows / Linux) | À confirmer (CTO) |
| Version minimale de Docker (et Docker Compose ?) | À confirmer (CTO) |
| Processeur minimal / recommandé | À confirmer (CTO) |
| Mémoire vive minimale / recommandée, sans IA | À confirmer (CTO) |
| Mémoire vive et GPU si IA locale (Ollama) | À confirmer (CTO) |
| Espace disque (application + documents + sauvegardes) | À confirmer (CTO) |
| Nombre d'utilisateurs simultanés pris en charge | À confirmer (CTO) |
| Accès des utilisateurs (navigateur, ports réseau, HTTPS) | À confirmer (CTO) |

## 2. Installation hors ligne
- Mode de livraison des images Docker sans Internet (clé USB, archive, autre) : À confirmer (CTO).
- Procédure pas à pas et durée estimée : À confirmer (CTO).
- Activation de la clé de licence (cf. article 5 du projet de contrat `outbox/direction/2026-12-07_contrat-licence-client.md`) : le mécanisme existe-t-il dans la v2.5 ? À confirmer (CTO).
- Test de bon fonctionnement après installation (recette) : À confirmer (CTO).

## 3. Exploitation
- Sauvegarde et restauration (quoi, comment, fréquence conseillée) : À confirmer (CTO).
- Mises à jour hors ligne (support, fréquence, retour arrière) : À confirmer (CTO).
- Journaux à collecter en cas d'incident, sans accès distant : À confirmer (CTO).

## 4. Support d'un client hors ligne (proposition à arbitrer)
- Canal de signalement : e-mail smartcell.opencore@gmail.com et téléphone 92548044 (contacts officiels, `context/societe.md`). Horaires : À confirmer (fondateur).
- Délai de réponse P1 : 2 h (mandat COO). Délai de rétablissement : À confirmer (fondateur + CTO).
- Intervention : à distance (si le client l'autorise) ou sur site ; qui se déplace et sous quel délai : À confirmer (fondateur).
