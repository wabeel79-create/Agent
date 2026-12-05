"""Tableau de bord chiffré de Kapsi by SmartCell, calculé uniquement à partir des fichiers de data/.

Usage :
  python3 scripts/kpi.py                 écrit reports/kpi-AAAA-MM-JJ.md et l'affiche
  python3 scripts/kpi.py --json          affiche les chiffres en JSON (pour les agents)
  python3 scripts/kpi.py --date 2027-01-31   calcule « au » jour donné
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

import kdata

OPEN_DEALS = {"decouverte", "demo", "proposition", "negociation"}
SLA_DAYS = {"P1": 1, "P2": 3, "P3": 10, "P4": 15}
UNPAID = {"emise", "partielle"}
BILLED = {"emise", "payee", "partielle"}


def _by_cur(rows, key, cur="devise"):
    out = defaultdict(float)
    for r in rows:
        out[r.get(cur) or "?"] += kdata.num(r.get(key))
    return {k: round(v, 2) for k, v in sorted(out.items())}


def _rates(at):
    best = {}
    for r in kdata.read("data/finance/taux_change.csv"):
        d = kdata.date(r["date"])
        if d and d <= at and (r["devise"] not in best or d >= best[r["devise"]][0]):
            best[r["devise"]] = (d, kdata.num(r["tnd_par_unite"]))
    rates = {k: v for k, (_, v) in best.items() if v > 0}
    rates["TND"] = 1.0
    return rates


def _tnd(amounts: dict, rates: dict):
    """Total en TND si tous les taux sont connus, sinon None (jamais de conversion approximative)."""
    if any(c not in rates for c in amounts):
        return None
    return round(sum(v * rates[c] for c, v in amounts.items()), 2)


def compute(at=None) -> dict:
    at = at or kdata.today()
    month = at.strftime("%Y-%m")
    rates = _rates(at)

    comptes = kdata.read("data/crm/comptes.csv")
    by_type = defaultdict(int)
    for r in comptes:
        by_type[r["type"] or "?"] += 1

    subs = [r for r in kdata.read("data/finance/abonnements.csv") if r["statut"] == "actif"]
    mrr = _by_cur(subs, "montant_mensuel")

    inv = kdata.read("data/finance/factures.csv")
    pays = kdata.read("data/finance/paiements.csv")
    paid_by_inv = defaultdict(float)
    for p in pays:
        paid_by_inv[p["facture_numero"]] += kdata.num(p["montant"])
    billed_month = _by_cur([r for r in inv if r["statut"] in BILLED and r["date"].startswith(month)], "montant_ht")
    cash_month = _by_cur([p for p in pays if p["date"].startswith(month)], "montant")

    buckets = {"non_echu": defaultdict(float), "1_30": defaultdict(float), "31_60": defaultdict(float), "plus_60": defaultdict(float)}
    overdue = []
    for r in inv:
        if r["statut"] not in UNPAID:
            continue
        due = kdata.date(r["date_echeance"]) or kdata.date(r["date"]) or at
        left = round(kdata.num(r["montant_ttc"]) - kdata.num(r["retenue_source"]) - paid_by_inv[r["numero"]], 2)
        if left <= 0:
            continue
        late = (at - due).days
        b = "non_echu" if late <= 0 else "1_30" if late <= 30 else "31_60" if late <= 60 else "plus_60"
        buckets[b][r["devise"]] += left
        if late > 0:
            overdue.append({"numero": r["numero"], "client": r["client"], "reste": left, "devise": r["devise"], "jours_retard": late})
    ar = {k: {c: round(v, 2) for c, v in d.items()} for k, d in buckets.items()}

    opps = kdata.read("data/crm/opportunites.csv")
    open_ = [o for o in opps if o["etape"] in OPEN_DEALS]
    weighted = defaultdict(float)
    for o in open_:
        weighted[o["devise"] or "?"] += kdata.num(o["montant"]) * kdata.num(o["probabilite"]) / 100
    stages = defaultdict(int)
    for o in open_:
        stages[o["etape"]] += 1
    stale = [o["id"] for o in open_ if (kdata.date(o["maj_le"]) or at) < at.fromordinal(at.toordinal() - 14)]
    unpriced = [o["id"] for o in open_ if not o["montant"]]
    won = sum(o["etape"] == "gagnee" for o in opps)
    lost = sum(o["etape"] == "perdue" for o in opps)

    dep = kdata.read("data/finance/depenses.csv")
    dep_month = [d for d in dep if d["date"].startswith(month)]
    dep_cat = defaultdict(lambda: defaultdict(float))
    for d in dep_month:
        dep_cat[d["categorie"] or "?"][d["devise"]] += kdata.num(d["montant"])

    tickets = kdata.read("data/support/tickets.csv")
    open_t = [t for t in tickets if t["statut"] in {"ouvert", "en_cours"}]
    late_t = []
    for t in open_t:
        d = kdata.date(t["date_ouverture"])
        if d and (at - d).days > SLA_DAYS.get(t["priorite"], 15):
            late_t.append({"id": t["id"], "priorite": t["priorite"], "jours": (at - d).days, "sujet": t["sujet"]})
    prio = defaultdict(int)
    for t in open_t:
        prio[t["priorite"] or "?"] += 1

    cal = kdata.read("data/marketing/calendrier.csv")
    cal_status = defaultdict(int)
    for c in cal:
        cal_status[c["statut"] or "?"] += 1
    camps = kdata.read("data/marketing/campagnes.csv")

    societe = kdata.config("societe")
    missing_cfg = [k for k, v in {"banque": societe["banque"]["nom"], "swift_bic": societe["banque"]["swift_bic"],
                                  "rib_iban": societe["banque"]["rib_iban"], "matricule_fiscal": societe["matricule_fiscal"]}.items()
                   if not v or v.startswith("À compléter")]

    return {
        "au": at.isoformat(), "mois": month,
        "clients": dict(by_type),
        "revenus": {"mrr": mrr, "mrr_tnd": _tnd(mrr, rates), "facture_mois_ht": billed_month, "encaisse_mois": cash_month},
        "creances": {"par_anciennete": ar, "en_retard": sorted(overdue, key=lambda x: -x["jours_retard"])},
        "pipeline": {"ouvertes": len(open_), "par_etape": dict(stages), "montant": _by_cur(open_, "montant"),
                     "pondere": {k: round(v, 2) for k, v in sorted(weighted.items())},
                     "sans_montant": unpriced, "bloquees_14j": stale, "gagnees": won, "perdues": lost,
                     "taux_gain": round(100 * won / (won + lost)) if won + lost else None},
        "depenses": {"mois": {k: {c: round(v, 2) for c, v in d.items()} for k, d in dep_cat.items()},
                     "total_mois": _by_cur(dep_month, "montant")},
        "support": {"ouverts": len(open_t), "par_priorite": dict(prio), "hors_delai": late_t},
        "marketing": {"calendrier": dict(cal_status), "leads_campagnes": int(sum(kdata.num(c["leads"]) for c in camps))},
        "alertes": ([f"Configuration à compléter : {', '.join(missing_cfg)} (config/societe.json)"] if missing_cfg else [])
                   + [f"Facture {o['numero']} en retard de {o['jours_retard']} jours" for o in overdue if o["jours_retard"] > 60]
                   + [f"Ticket {t['id']} ({t['priorite']}) hors délai" for t in late_t if t["priorite"] in {"P1", "P2"}]
                   + ([f"Opportunités sans montant : {', '.join(unpriced)}"] if unpriced else []),
    }


def _fmt(d: dict) -> str:
    return " · ".join(f"{v:,.2f} {k}".replace(",", " ") for k, v in d.items()) or "0"


def markdown(k: dict) -> str:
    r, p, s = k["revenus"], k["pipeline"], k["support"]
    ar = k["creances"]["par_anciennete"]
    lines = [f"# Tableau de bord Kapsi — au {k['au']}", "",
             "Chiffres calculés par `scripts/kpi.py` à partir de `data/` (aucune estimation).", "",
             "## Alertes", *([f"- {a}" for a in k["alertes"]] or ["- Aucune"]), "",
             "## Revenus",
             f"- Revenu récurrent mensuel (MRR) : {_fmt(r['mrr'])}" + (f" (≈ {r['mrr_tnd']:,.2f} TND)".replace(",", " ") if r["mrr_tnd"] else ""),
             f"- Facturé ce mois (HT) : {_fmt(r['facture_mois_ht'])}",
             f"- Encaissé ce mois : {_fmt(r['encaisse_mois'])}", "",
             "## Créances (reste à encaisser)",
             f"- Non échues : {_fmt(ar['non_echu'])}", f"- Retard 1–30 j : {_fmt(ar['1_30'])}",
             f"- Retard 31–60 j : {_fmt(ar['31_60'])}", f"- Retard plus de 60 j : {_fmt(ar['plus_60'])}", "",
             "## Pipeline commercial",
             f"- Opportunités ouvertes : {p['ouvertes']} ({', '.join(f'{e} {n}' for e, n in p['par_etape'].items()) or '—'})",
             f"- Montant : {_fmt(p['montant'])} ; pondéré : {_fmt(p['pondere'])}",
             f"- Gagnées / perdues : {p['gagnees']} / {p['perdues']}" + (f" (taux de gain {p['taux_gain']} %)" if p["taux_gain"] is not None else ""),
             f"- Bloquées depuis 14 jours : {', '.join(p['bloquees_14j']) or 'aucune'}", "",
             "## Clients", f"- {', '.join(f'{t} : {n}' for t, n in k['clients'].items()) or 'aucun'}", "",
             "## Dépenses du mois", f"- Total : {_fmt(k['depenses']['total_mois'])}",
             *[f"- {c} : {_fmt(v)}" for c, v in k["depenses"]["mois"].items()], "",
             "## Support",
             f"- Tickets ouverts : {s['ouverts']} ({', '.join(f'{p_} {n}' for p_, n in sorted(s['par_priorite'].items())) or '—'})",
             f"- Hors délai : {', '.join(t['id'] for t in s['hors_delai']) or 'aucun'}", "",
             "## Marketing",
             f"- Calendrier : {', '.join(f'{st} {n}' for st, n in k['marketing']['calendrier'].items()) or 'vide'}",
             f"- Leads issus des campagnes : {k['marketing']['leads_campagnes']}", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--date")
    a = ap.parse_args(argv)
    k = compute(kdata.today(a.date))
    if a.json:
        print(json.dumps(k, ensure_ascii=False, indent=2))
        return 0
    md = markdown(k)
    out = kdata.path(f"reports/kpi-{k['au']}.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"→ {out.relative_to(kdata.ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
