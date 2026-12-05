"""Prépare une facture BROUILLON (HTML imprimable en PDF) et l'enregistre dans data/finance/factures.csv.

La facture n'est jamais émise par ce script : le fondateur la valide (/valider) puis passe son statut à « emise ».

Exemples :
  python3 scripts/invoice.py --compte C001 --ligne "Licence annuelle Kapsi-Q on-premise|1|6000" --devise TND
  python3 scripts/invoice.py --client "Gulf Quality Co." --pays "Arabie saoudite" --devise USD --langue en \\
      --ligne "Kapsi-Q Pro (12 months)|12|149" --retenue 15
  Ajouter --dry-run pour voir le calcul sans rien écrire.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import sys

import kdata

L = {
    "fr": {"title": "FACTURE", "draft": "BROUILLON — à valider avant émission", "no": "N°", "date": "Date", "due": "Échéance",
           "to": "Facturé à", "desc": "Désignation", "qty": "Qté", "unit": "Prix unitaire HT", "total": "Total HT",
           "ht": "Total HT", "vat": "TVA", "ttc": "Total TTC", "wht": "Retenue à la source", "net": "Net à payer",
           "bank": "Règlement par virement", "holder": "Titulaire", "bankname": "Banque", "swift": "SWIFT / BIC",
           "iban": "RIB / IBAN", "mf": "Matricule fiscal", "ref": "Merci d'indiquer le numéro de facture en référence du virement."},
    "en": {"title": "INVOICE", "draft": "DRAFT — to be approved before issue", "no": "No.", "date": "Date", "due": "Due date",
           "to": "Bill to", "desc": "Description", "qty": "Qty", "unit": "Unit price (excl. tax)", "total": "Total excl. tax",
           "ht": "Total excl. tax", "vat": "VAT", "ttc": "Total incl. tax", "wht": "Withholding tax", "net": "Net payable",
           "bank": "Payment by bank transfer", "holder": "Account holder", "bankname": "Bank", "swift": "SWIFT / BIC",
           "iban": "IBAN / account", "mf": "Tax ID", "ref": "Please quote the invoice number as the transfer reference."},
}


def next_number(year: int, prefix: str) -> str:
    seq = [int(r["numero"].rsplit("-", 1)[1]) for r in kdata.read("data/finance/factures.csv")
           if r["numero"].startswith(f"{prefix}-{year}-") and r["numero"].rsplit("-", 1)[1].isdigit()]
    return f"{prefix}-{year}-{(max(seq) + 1) if seq else 1:04d}"


def parse_line(s: str) -> dict:
    parts = [p.strip() for p in s.split("|")]
    if len(parts) != 3:
        raise ValueError(f"Ligne « {s} » : format attendu « désignation|quantité|prix unitaire HT »")
    q, u = kdata.num(parts[1]), kdata.num(parts[2])
    if q <= 0 or u < 0:
        raise ValueError(f"Ligne « {s} » : quantité et prix doivent être positifs")
    return {"desc": parts[0], "qty": q, "unit": u, "total": round(q * u, 3)}


def build(a) -> dict:
    cfg = kdata.config("societe")
    fac = cfg["facturation"]
    client, pays = a.client, a.pays
    if a.compte:
        acc = next((r for r in kdata.read("data/crm/comptes.csv") if r["id"] == a.compte), None)
        if not acc:
            raise ValueError(f"Compte « {a.compte} » absent de data/crm/comptes.csv")
        client = client or acc["nom"]
        pays = pays or acc["pays"]
    if not client:
        raise ValueError("Indiquer --compte ou --client")
    pays = pays or "Tunisie"
    lines = [parse_line(x) for x in a.ligne]
    if not lines:
        raise ValueError("Au moins une ligne --ligne est nécessaire")
    export = pays.strip().lower() != "tunisie"
    tva = a.tva if a.tva is not None else fac["tva_par_defaut"]["export" if export else "Tunisie"]
    ht = round(sum(x["total"] for x in lines), 3)
    vat = round(ht * tva / 100, 3)
    ttc = round(ht + vat, 3)
    wht = round(ttc * a.retenue / 100, 3) if a.retenue else 0.0
    d = kdata.today(a.date)
    mentions = []
    if export and a.tva is None:
        mentions.append(fac["mention_export"])
    if "saoudite" in pays.lower() or "saudi" in pays.lower():
        mentions.append(fac["mention_retenue_ksa"])
    if a.notes:
        mentions.append(a.notes)
    warn = [k for k, v in {"SWIFT/BIC": cfg["banque"]["swift_bic"], "RIB/IBAN": cfg["banque"]["rib_iban"],
                           "banque": cfg["banque"]["nom"], "matricule fiscal": cfg["matricule_fiscal"]}.items()
            if not v or v.startswith("À compléter")]
    return {"numero": a.numero or next_number(d.year, fac["prefixe"]), "date": d.isoformat(),
            "echeance": (d + dt.timedelta(days=a.echeance if a.echeance is not None else fac["echeance_jours"])).isoformat(),
            "compte_id": a.compte or "", "client": client, "pays": pays, "devise": a.devise, "langue": a.langue,
            "lignes": lines, "ht": ht, "taux_tva": tva, "tva": vat, "ttc": ttc, "retenue": wht, "net": round(ttc - wht, 3),
            "mentions": mentions, "a_completer": warn, "societe": cfg}


def money(v: float, cur: str) -> str:
    dec = 3 if cur == "TND" else 2
    return f"{v:,.{dec}f}".replace(",", " ") + f" {cur}"


def to_html(f: dict) -> str:
    t, s, e = L[f["langue"]], f["societe"], html.escape
    rows = "".join(f"<tr><td>{e(x['desc'])}</td><td class='n'>{x['qty']:g}</td><td class='n'>{money(x['unit'], f['devise'])}</td>"
                   f"<td class='n'>{money(x['total'], f['devise'])}</td></tr>" for x in f["lignes"])
    tot = [(t["ht"], f["ht"]), (f"{t['vat']} {f['taux_tva']:g} %", f["tva"]), (t["ttc"], f["ttc"])]
    if f["retenue"]:
        tot += [(t["wht"], -f["retenue"]), (t["net"], f["net"])]
    tot_html = "".join(f"<tr><td>{e(k)}</td><td class='n'>{money(v, f['devise'])}</td></tr>" for k, v in tot)
    b = s["banque"]

    def val(v):
        return f"<mark>{e(v)}</mark>" if (not v or v.startswith("À compléter")) else e(v)
    mentions = "".join(f"<p class='m'>{e(m)}</p>" for m in f["mentions"])
    return f"""<!DOCTYPE html><html lang="{f['langue']}"><head><meta charset="utf-8"><title>{e(f['numero'])}</title>
<style>body{{font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif;color:#1d1d2b;max-width:820px;margin:32px auto;padding:0 24px}}
.top{{display:flex;justify-content:space-between;align-items:flex-start}}.logo{{font-size:40px;color:#7c3aed;font-weight:700}}
h1{{letter-spacing:.08em;margin:0}}.draft{{background:#fff3cd;border:1px solid #e0b100;padding:6px 10px;margin:16px 0;font-weight:600}}
table{{width:100%;border-collapse:collapse;margin:16px 0}}th,td{{padding:8px;border-bottom:1px solid #ddd;text-align:left}}
th{{background:#f4f0fb}}.n{{text-align:right;white-space:nowrap}}.tot{{width:50%;margin-left:auto}}.tot tr:last-child td{{font-weight:700}}
.m{{font-size:12px;color:#555}}mark{{background:#ffe08a}}@media print{{.draft{{display:none}}}}</style></head><body>
<div class="draft">{t['draft']}</div>
<div class="top"><div><div class="logo">Ψ</div><b>{e(s['raison_sociale'])}</b><br>{e(s['marque'])}<br>{e(s['pays'])}<br>
{e(s['email'])} · {e(s['telephone'])}<br>{t['mf']} : {val(s['matricule_fiscal'])}</div>
<div style="text-align:right"><h1>{t['title']}</h1>{t['no']} <b>{e(f['numero'])}</b><br>{t['date']} : {f['date']}<br>{t['due']} : {f['echeance']}</div></div>
<p><b>{t['to']} :</b><br>{e(f['client'])}<br>{e(f['pays'])}</p>
<table><tr><th>{t['desc']}</th><th class="n">{t['qty']}</th><th class="n">{t['unit']}</th><th class="n">{t['total']}</th></tr>{rows}</table>
<table class="tot">{tot_html}</table>{mentions}
<h3>{t['bank']}</h3><table><tr><td>{t['holder']}</td><td>{e(b['titulaire'])}</td></tr><tr><td>{t['bankname']}</td><td>{val(b['nom'])}</td></tr>
<tr><td>{t['swift']}</td><td>{val(b['swift_bic'])}</td></tr><tr><td>{t['iban']}</td><td>{val(b['rib_iban'])}</td></tr></table>
<p class="m">{t['ref']}</p></body></html>"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--compte", help="identifiant du compte dans data/crm/comptes.csv")
    ap.add_argument("--client", help="nom du client (sinon pris dans le CRM)")
    ap.add_argument("--pays")
    ap.add_argument("--devise", default="TND", choices=["TND", "EUR", "USD", "SAR", "AED", "QAR"])
    ap.add_argument("--ligne", action="append", default=[], help="« désignation|quantité|prix unitaire HT » (répétable)")
    ap.add_argument("--tva", type=float, help="taux de TVA en %% (par défaut : config/societe.json)")
    ap.add_argument("--retenue", type=float, default=0, help="retenue à la source en %% du TTC (ex. 15 pour une licence en Arabie saoudite)")
    ap.add_argument("--echeance", type=int, help="délai de paiement en jours")
    ap.add_argument("--date")
    ap.add_argument("--numero", help="forcer un numéro (sinon le suivant de l'année)")
    ap.add_argument("--langue", default="fr", choices=["fr", "en"])
    ap.add_argument("--notes")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        f = build(a)
    except ValueError as err:
        print(f"Erreur : {err}", file=sys.stderr)
        return 2
    if any(r["numero"] == f["numero"] for r in kdata.read("data/finance/factures.csv")):
        print(f"Erreur : le numéro {f['numero']} existe déjà", file=sys.stderr)
        return 2
    summary = {k: f[k] for k in ("numero", "date", "echeance", "client", "pays", "devise", "ht", "taux_tva", "tva", "ttc", "retenue", "net", "mentions", "a_completer")}
    if a.dry_run:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    out = kdata.path(f"outbox/finance/{f['numero']}.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_html(f), encoding="utf-8")
    kdata.append("data/finance/factures.csv", {
        "numero": f["numero"], "date": f["date"], "compte_id": f["compte_id"], "client": f["client"], "pays": f["pays"],
        "devise": f["devise"], "montant_ht": f["ht"], "taux_tva": f["taux_tva"], "montant_tva": f["tva"], "montant_ttc": f["ttc"],
        "retenue_source": f["retenue"], "statut": "brouillon", "date_echeance": f["echeance"]})
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"→ brouillon : {out.relative_to(kdata.ROOT)} (statut « brouillon » dans data/finance/factures.csv)")
    if f["a_completer"]:
        print(f"⚠ À compléter dans config/societe.json : {', '.join(f['a_completer'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
