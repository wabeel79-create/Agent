"""Vérifie les données de kapsi-ops : en-têtes, valeurs autorisées, dates, nombres, identifiants, liens vers les comptes.

Usage : python3 scripts/check_data.py      (code de sortie 1 s'il y a des erreurs)
"""
from __future__ import annotations

import sys

import kdata

NUMERIC = {"montant", "probabilite", "montant_ht", "taux_tva", "montant_tva", "montant_ttc", "retenue_source",
           "frais", "montant_mensuel", "tnd_par_unite", "budget", "leads", "clics", "impressions"}
DATES = {"cree_le", "date_cloture_prevue", "date_prochaine_action", "maj_le", "date", "date_ouverture",
         "date_resolution", "date_echeance", "date_paiement", "debut", "fin"}
IDS = {"data/crm/comptes.csv": "id", "data/crm/contacts.csv": "id", "data/crm/opportunites.csv": "id",
       "data/support/tickets.csv": "id", "data/finance/factures.csv": "numero", "data/finance/abonnements.csv": "id",
       "data/marketing/campagnes.csv": "id"}


def check() -> list[str]:
    schema = kdata.config("schema")
    errors: list[str] = []
    comptes = {r["id"] for r in kdata.read("data/crm/comptes.csv")}
    for rel, cols in schema["colonnes"].items():
        if not kdata.path(rel).exists():
            errors.append(f"{rel} : fichier manquant")
            continue
        if kdata.header(rel) != cols:
            errors.append(f"{rel} : en-têtes différents du schéma ({', '.join(cols)})")
            continue
        enums = schema["valeurs"].get(rel, {})
        seen = set()
        for i, r in enumerate(kdata.read(rel), start=2):
            where = f"{rel} ligne {i}"
            for c, allowed in enums.items():
                if r.get(c) and r[c] not in allowed:
                    errors.append(f"{where} : {c} = « {r[c]} » (attendu : {', '.join(allowed)})")
            for c in cols:
                v = (r.get(c) or "").strip()
                if not v:
                    continue
                if c in DATES and kdata.date(v) is None:
                    errors.append(f"{where} : {c} = « {v} » n'est pas une date AAAA-MM-JJ")
                if c in NUMERIC and kdata.num(v) == 0 and v.strip("0.,") != "":
                    errors.append(f"{where} : {c} = « {v} » n'est pas un nombre")
            key = IDS.get(rel)
            if key:
                if not r.get(key):
                    errors.append(f"{where} : identifiant {key} vide")
                elif r[key] in seen:
                    errors.append(f"{where} : identifiant {key} « {r[key]} » en double")
                seen.add(r.get(key))
            if "compte_id" in r and r["compte_id"] and r["compte_id"] not in comptes:
                errors.append(f"{where} : compte_id « {r['compte_id']} » absent de data/crm/comptes.csv")
    return errors


def main() -> int:
    errs = check()
    if errs:
        print(f"{len(errs)} erreur(s) :")
        print("\n".join(f"- {e}" for e in errs))
        return 1
    print("Données valides.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
