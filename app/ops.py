"""Kapsi Ops : centre des opérations des 52 agents.

Kapsi Ops regroupe toute la flotte d'agents en équipes, mesure leur activité (exécutions, réussite, durée),
consolide les alertes de tout le cabinet et apporte 22 nouveaux agents :
  - 8 experts normes (un par norme couverte), qui travaillent sur le dossier d'un client ;
  - 14 agents d'opérations du cabinet, qui travaillent sur l'ensemble des clients (portefeuille, cycles
    de certification, planning des audits, relances, documents, charge, veille, flotte, sécurité, hygiène
    des données, affaires, alertes, rapport hebdomadaire) et un superviseur qui les fait tous passer.

Mandat : les agents Ops lisent tout le cabinet et produisent des documents au statut « À valider ».
Ils ne changent aucun statut, ne suppriment rien et ne valident rien. Seuls les experts normes ouvrent
des actions (statut « Ouverte », sans doublon) sur les exigences non conformes propres à leur norme.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import threading
import time

from . import agents, engine, files, store
from .llm import PRESETS

CABINET_ID = 0          # les agents du cabinet s'exécutent sur un « client » technique 0, jamais listé
CABINET_STD = "Multi-normes"

RIGHTS = ["Lire les projets, diagnostics, audits, actions, formations, documents et exécutions de tout le cabinet",
          "Préparer des documents de pilotage (statut « À valider »)", "Consolider les alertes et désigner qui relancer",
          "Experts normes : ouvrir une action (« Ouverte », sans doublon) sur une exigence non conforme de leur norme"]
FORBIDDEN = ["Changer un statut saisi par une personne", "Supprimer une donnée", "Valider un document", "Délivrer ou promettre un certificat"]


def cabinet_name() -> str:
    return store.get_setting("ops.cabinet") or "Cabinet"


def cabinet_client() -> dict:
    return {"id": CABINET_ID, "name": cabinet_name(), "sector": "Conseil ISO", "size": "", "activities": "", "contact": ""}


def _today(days: int = 0) -> str:
    return (dt.date.today() + dt.timedelta(days=days)).isoformat()


def _date(s: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def _add_months(d: dt.date, m: int) -> dt.date:
    y, mo = divmod(d.month - 1 + m, 12)
    return dt.date(d.year + y, mo + 1, min(d.day, 28))


def _clients() -> list[dict]:
    return store.list_clients()


def _names() -> dict:
    return {c["id"]: c["name"] for c in _clients()} | {CABINET_ID: cabinet_name()}


def _doc(r, title: str, sections: list[dict], footer: str | None = None, std: str | None = None) -> int:
    return r.doc({"kind": "ops", "title": title, "client": r.client["name"], "date": _today(), "ai": False, "standard": std or r.std,
                  "footer": footer or "Préparé par Kapsi Ops. Document de pilotage interne au cabinet, à valider par le responsable du cabinet.",
                  "sections": sections})


# ======================================================================= experts normes (8)
# Points de vigilance rédigés par SmartCell (résumés, pas le texte des normes).
EXPERTS = {
    "ISO 9001": ("Expert ISO 9001", ["Approche processus réellement pilotée (indicateurs par processus, pas seulement une cartographie)",
                 "Revue des exigences avant engagement (8.2) et maîtrise des prestataires externes (8.4)",
                 "Traitement des non-conformités produit et des réclamations jusqu'à l'efficacité des actions",
                 "Transition ISO 9001:2026 : culture qualité, éthique et changement climatique dans le contexte (à vérifier contre le texte publié)"],
                 ["Évaluation fournisseurs", "Revue des exigences", "satisfaction", "non conformes"]),
    "ISO 14001": ("Expert ISO 14001", ["Analyse environnementale cohérente avec le cycle de vie (6.1.2)",
                  "Registre des obligations de conformité tenu à jour et évaluation de conformité (9.1.2)",
                  "Situations d'urgence identifiées et exercices réalisés (8.2)", "Prise en compte du changement climatique dans le contexte (amendement 2024)"],
                  ["aspects", "obligations de conformité", "urgence"]),
    "ISO 45001": ("Expert ISO 45001", ["Consultation et participation des travailleurs non cadres (5.4)",
                  "DUER à jour, hiérarchie des mesures de prévention (8.1.2)", "Enquêtes d'incidents et presque-accidents jusqu'à la cause (10.2)",
                  "Exigences légales SST et évaluation de conformité"], ["DUER", "exigences légales", "incident"]),
    "ISO 21001": ("Expert ISO 21001", ["Besoins spécifiques des apprenants (5.1.3, édition 2025)", "Protection et transparence des données des apprenants (8.5.5)",
                  "Maîtrise des éléments de sortie éducatifs non conformes (8.7)", "Conception des programmes et évaluation des apprentissages (8.3, 8.5)"],
                  ["programmes", "apprenants", "transition"]),
    "ISO 27001": ("Expert ISO 27001", ["Méthode d'appréciation des risques reproductible (6.1.2) et plan de traitement (6.1.3)",
                  "Déclaration d'applicabilité justifiant chacune des 93 mesures de l'annexe A", "Mesures technologiques A.8 (sauvegardes, journalisation, vulnérabilités)",
                  "Transition vers l'édition 2022 achevée (certificats 2013 expirés fin octobre 2025)"], ["applicabilité", "appréciation des risques", "traitement"]),
    "ISO 50001": ("Expert ISO 50001", ["Revue énergétique et usages énergétiques significatifs (6.3)", "Indicateurs de performance énergétique et situation de référence (6.4, 6.5)",
                  "Plan de collecte des données énergétiques (6.6)", "Amélioration démontrée de la performance énergétique"], ["énergétique", "UES", "IPÉ"]),
    "ISO 22000": ("Expert ISO 22000", ["Programmes prérequis adaptés à chaque zone (8.2)", "Traçabilité amont / aval testée (8.3)",
                  "Plan HACCP : CCP et PRPo validés et surveillés (8.5)", "Retrait / rappel exercé et vérification du système (8.9)"], ["HACCP", "PRP", "traçabilité"]),
    "ISO 42001": ("Expert ISO 42001", ["Inventaire des systèmes d'IA et de leur rôle (fournisseur, utilisateur)", "Appréciation des risques IA (6.1.2) et traitement",
                  "Évaluation d'impact des systèmes d'IA sur les personnes (6.1.4)", "Mesures de l'annexe A et cycle de vie des systèmes d'IA"], ["IA", "impact", "risques"]),
}
EXPERT_KEYS = {f"expert_{std.split()[1]}": std for std in EXPERTS}


def _has_doc(docs: list[dict], key_doc: str) -> bool:
    words = [w for w in re.findall(r"[\wÀ-ÿ]{5,}", key_doc.lower()) if w not in agents.STOP]
    t = [d["title"].lower() for d in docs]
    return bool(words) and any(all(w in x for w in words[:2]) for x in t)


def run_expert(r, std: str) -> dict:
    name, focus, _ = EXPERTS[std]
    clauses = engine.clauses(std)
    specific = [c for c in clauses if c.get("specific") or c["id"] in {s["id"] for s in engine.STANDARDS[std]["specific"]}]
    gap = store.get_gap(r.cid, std)
    gs = engine.gap_score(std, gap)
    k = agents.readiness(r.cid, std)
    docs = [d for d in store.list_documents(r.cid) if (d["standard"] or "").startswith(std)]
    key_docs = engine.STANDARDS[std]["key_docs"]
    missing = [kd for kd in key_docs if not _has_doc(docs, kd)]
    acts = store.list_actions(r.cid, std)
    covered = {a["clause"] for a in acts if a["status"] != "Clôturée"}
    rows, opened = [], 0
    for c in specific:
        st = (gap.get(c["id"]) or {}).get("status")
        rows.append([c["id"], c["title"], engine.GAP_STATUS.get(st, "Non évalué"), (c.get("evidence") or ["—"])[0]])
        if st == "NC" and c["id"] not in covered:
            store.add_action(r.cid, {"standard": std, "source": name, "clause": c["id"], "finding": f"Exigence {c['id']} ({c['title']}) non conforme au diagnostic.",
                                     "cause": "À analyser avec le client.", "action": f"Mettre en place : {c.get('summary') or c['title']}", "owner": "Consultant en charge",
                                     "due": _today(45), "status": "Ouverte"})
            opened += 1
    evaluated = sum(1 for c in specific if (gap.get(c["id"]) or {}).get("status"))
    r.log(f"{name} : {len(specific)} exigence(s) propre(s) à la norme, {evaluated} évaluée(s), {len(missing)} document(s) clé(s) à produire, {opened} action(s) ouverte(s).",
          "warn" if missing or opened else "ok")
    _doc(r, f"Note d'expertise {std} — {r.client['name']}", [
        {"heading": "En bref", "paragraphs": [f"Conformité du diagnostic : {gs['score'] if gs['score'] is not None else '—'} %. Indice de préparation : {k['score']}/100 ({k['verdict']}). "
                                              f"{evaluated}/{len(specific)} exigences propres à {std} évaluées ; {len(key_docs) - len(missing)}/{len(key_docs)} documents clés présents."]},
        {"heading": f"Exigences propres à {std}", "table": {"columns": ["Exigence", "Titre", "Diagnostic", "Preuve attendue"], "rows": rows}},
        {"heading": "Documents clés", "table": {"columns": ["Document", "Statut"], "rows": [[kd, "À produire" if kd in missing else "Présent"] for kd in key_docs]}},
        {"heading": "Points de vigilance de l'expert", "bullets": focus},
        {"heading": "Ce que l'expert a fait", "bullets": [f"Relu le diagnostic {std} et les {len(docs)} document(s) du dossier", f"Ouvert {opened} action(s) sur des exigences non conformes (statut « Ouverte », à confirmer)",
                                                          "Préparé cette note au statut « À valider »"]}],
        footer=f"Note préparée par l'agent {name}. À relire par le consultant ; la décision de certification appartient à un organisme accrédité.", std=std)
    return {"standard": std, "missing": len(missing), "opened": opened}


# ======================================================================= agents d'opérations du cabinet (14)
def portfolio() -> list[dict]:
    names = _names()
    out = []
    for p in store.list_projects():
        if p["client_id"] not in names or p["client_id"] == CABINET_ID:
            continue
        k = agents.readiness(p["client_id"], p["standard"])
        risk = "Élevé" if k["score"] < 40 or k["overdue"] >= 3 else "Moyen" if k["score"] < 70 else "Faible"
        out.append({"client_id": p["client_id"], "client": names[p["client_id"]], "standard": p["standard"], "score": k["score"], "verdict": k["verdict"],
                    "gap": k["gap"], "roadmap": k["roadmap"], "overdue": k["overdue"], "risk": risk})
    return sorted(out, key=lambda x: x["score"])


def agent_portefeuille(r) -> None:
    p = portfolio()
    hi = [x for x in p if x["risk"] == "Élevé"]
    ready = [x for x in p if x["score"] >= 85]
    r.log(f"Portefeuille : {len(p)} projet(s), {len(hi)} à risque élevé, {len(ready)} prêt(s) pour la certification.", "warn" if hi else "ok")
    _doc(r, f"Revue du portefeuille — {_today()}", [
        {"heading": "En bref", "paragraphs": [f"{len(p)} projet(s) de mise en place sur {len({x['client_id'] for x in p})} client(s). Indice moyen : {round(sum(x['score'] for x in p) / len(p)) if p else 0}/100. "
                                              f"{len(hi)} projet(s) à risque élevé, {len(ready)} prêt(s) pour l'audit de certification."]},
        {"heading": "Projets (du plus fragile au plus avancé)", "table": {"columns": ["Client", "Norme", "Indice", "Diagnostic", "Feuille de route", "Actions en retard", "Risque"],
                                                                          "rows": [[x["client"], x["standard"], f"{x['score']}/100", f"{x['gap'] if x['gap'] is not None else '—'} %", f"{x['roadmap']} %", x["overdue"], x["risk"]] for x in p]}},
        {"heading": "À arbitrer en réunion de cabinet", "bullets": [f"{x['client']} · {x['standard']} : {x['verdict'].lower()} ({x['score']}/100)" for x in hi[:10]] or ["Aucun projet à risque élevé."]}])
    r.out["portfolio"] = {"projects": len(p), "high_risk": len(hi), "ready": len(ready)}


def cycles() -> list[dict]:
    """Cycle de certification de 3 ans déduit des audits : surveillances à 12 et 24 mois, renouvellement à 36 mois."""
    names = _names()
    out = []
    by: dict[tuple, list] = {}
    for a in store.list_audits():
        for s in a["standards"]:
            by.setdefault((a["client_id"], s), []).append(a)
    for (cid, std), al in by.items():
        if cid not in names:
            continue
        base = sorted([a for a in al if a["type"] in ("stage2", "recertification") and _date(a["date"])], key=lambda a: a["date"])
        if not base:
            continue
        d0 = _date(base[-1]["date"])
        done = {a["type"]: a for a in al if _date(a["date"]) and _date(a["date"]) > d0}
        steps = [("Surveillance 1", _add_months(d0, 12), "surveillance"), ("Surveillance 2", _add_months(d0, 24), "surveillance"), ("Renouvellement", _add_months(d0, 36), "recertification")]
        n_surv = sum(1 for a in al if a["type"] == "surveillance" and _date(a["date"]) and _date(a["date"]) > d0)
        for i, (label, due, t) in enumerate(steps):
            realised = (t == "surveillance" and n_surv > i) or (t == "recertification" and t in done)
            if realised:
                continue
            days = (due - dt.date.today()).days
            out.append({"client_id": cid, "client": names[cid], "standard": std, "step": label, "due": due.isoformat(), "days": days,
                        "level": "alerte" if days <= 90 else "info", "since": d0.isoformat()})
            break
    return sorted(out, key=lambda x: x["due"])


def agent_cycles(r) -> None:
    cy = cycles()
    soon = [x for x in cy if x["days"] <= 90]
    r.log(f"Cycles de certification : {len(cy)} suivi(s), {len(soon)} échéance(s) à moins de 90 jours.", "warn" if soon else "ok")
    _doc(r, f"Cycles de certification — {_today()}", [
        {"heading": "Règle appliquée", "paragraphs": ["Cycle de trois ans à partir du dernier audit de certification (étape 2) ou de renouvellement : surveillance à 12 et 24 mois, renouvellement avant 36 mois. "
                                                      "Les dates exactes sont fixées par l'organisme certificateur du client."]},
        {"heading": "Prochaines échéances", "table": {"columns": ["Client", "Norme", "Échéance", "Date indicative", "Dans (jours)", "Depuis"],
                                                      "rows": [[x["client"], x["standard"], x["step"], x["due"], x["days"], x["since"]] for x in cy]}} if cy else {"heading": "Prochaines échéances", "paragraphs": ["Aucun client certifié enregistré (audit d'étape 2 ou de renouvellement daté)."]},
        {"heading": "À lancer", "bullets": [f"{x['client']} · {x['standard']} : préparer la {x['step'].lower()} (agent Pré-certification, audit à blanc)" for x in soon] or ["Rien à moins de 90 jours."]}])
    r.out["cycles"] = len(cy)


def agent_planning(r) -> None:
    names = _names()
    today = dt.date.today()
    up = [a for a in store.list_audits() if a["client_id"] in names and _date(a["date"]) and 0 <= (_date(a["date"]) - today).days <= 60]
    up.sort(key=lambda a: a["date"])
    by: dict[tuple, list] = {}
    for a in up:
        if a["lead_auditor"]:
            by.setdefault((a["date"][:10], a["lead_auditor"]), []).append(a)
    conflicts = [(d, who, al) for (d, who), al in by.items() if len(al) > 1]
    no_internal = [p for p in store.list_projects() if p["client_id"] in names and p["client_id"] != CABINET_ID
                   and not any(a["type"] == "interne" and p["standard"] in a["standards"] for a in store.list_audits(p["client_id"]))]
    r.log(f"Planning : {len(up)} audit(s) dans les 60 jours, {len(conflicts)} conflit(s) d'auditeur, {len(no_internal)} projet(s) sans audit interne.", "warn" if conflicts else "ok")
    _doc(r, f"Planning des audits (60 jours) — {_today()}", [
        {"heading": "Audits à venir", "table": {"columns": ["Date", "Client", "Type", "Normes", "Responsable d'audit"],
                                                "rows": [[a["date"], names[a["client_id"]], engine.AUDIT_TYPES.get(a["type"], a["type"]), ", ".join(a["standards"]), a["lead_auditor"] or "À désigner"] for a in up]}} if up else {"heading": "Audits à venir", "paragraphs": ["Aucun audit daté dans les 60 prochains jours."]},
        {"heading": "Conflits d'affectation", "bullets": [f"{d} : {who} est affecté à {len(al)} audits ({', '.join(names[a['client_id']] for a in al)})" for d, who, al in conflicts] or ["Aucun conflit."]},
        {"heading": "Projets sans audit interne", "bullets": [f"{names[p['client_id']]} · {p['standard']} : programmer un audit interne (agent Auditeur interne)" for p in no_internal[:20]] or ["Tous les projets ont un audit interne."]}])
    r.out["planning"] = {"upcoming": len(up), "conflicts": len(conflicts)}


def agent_relances(r) -> None:
    names = _names()
    today = _today()
    late_a = [a for a in store.list_actions() if a["client_id"] in names and a["status"] != "Clôturée" and a["due"] and a["due"] < today]
    late_t = [t for t in store.list_trainings() if t["client_id"] in names and t["status"] == "Planifiée" and t["planned"] and t["planned"] < today]
    owners: dict[str, int] = {}
    for a in late_a:
        owners[a["owner"] or "Non désigné"] = owners.get(a["owner"] or "Non désigné", 0) + 1
    r.log(f"Relances : {len(late_a)} action(s) et {len(late_t)} formation(s) en retard, {len(owners)} responsable(s) à relancer.", "warn" if late_a or late_t else "ok")
    _doc(r, f"Liste de relance — {_today()}", [
        {"heading": "Par responsable", "table": {"columns": ["Responsable", "Actions en retard"], "rows": sorted(([k, v] for k, v in owners.items()), key=lambda x: -x[1])}} if owners else {"heading": "Par responsable", "paragraphs": ["Aucune action en retard."]},
        {"heading": "Actions correctives échues", "table": {"columns": ["Client", "Norme", "Exigence", "Action", "Responsable", "Échéance"],
                                                            "rows": [[names[a["client_id"]], a["standard"], a["clause"], (a["action"] or "")[:90], a["owner"], a["due"]] for a in late_a[:60]]}} if late_a else {"heading": "Actions correctives échues", "paragraphs": ["Aucune."]},
        {"heading": "Formations prévues non réalisées", "bullets": [f"{names[t['client_id']]} · {t['module']} (prévue le {t['planned']})" for t in late_t[:30]] or ["Aucune."]}])
    r.out["relances"] = {"actions": len(late_a), "trainings": len(late_t)}


def agent_documents(r) -> None:
    names = _names()
    docs = [d for d in store.list_documents() if d["client_id"] in names]
    pend = [d for d in docs if d["status"] != "Validé"]
    old = [d for d in pend if _date(d["created_at"]) and (dt.date.today() - _date(d["created_at"])).days > 14]
    per: dict[str, list] = {}
    for d in pend:
        per.setdefault(names[d["client_id"]], []).append(d)
    rate = round(100 * (len(docs) - len(pend)) / len(docs)) if docs else 0
    r.log(f"Documents : {len(docs)} au total, {rate} % validés, {len(pend)} à valider dont {len(old)} depuis plus de 14 jours.", "warn" if old else "ok")
    _doc(r, f"Contrôle documentaire — {_today()}", [
        {"heading": "En bref", "paragraphs": [f"Taux de validation : {rate} %. {len(pend)} document(s) à valider, dont {len(old)} en attente depuis plus de 14 jours. "
                                              "Un document produit par un agent n'a de valeur qu'après relecture et validation par une personne compétente."]},
        {"heading": "À valider par client", "table": {"columns": ["Client", "À valider", "Plus ancien"], "rows": sorted(([k, len(v), min(x["created_at"] for x in v)[:10]] for k, v in per.items()), key=lambda x: -x[1])}} if per else {"heading": "À valider par client", "paragraphs": ["Tout est validé."]},
        {"heading": "En attente depuis plus de 14 jours", "bullets": [f"{names[d['client_id']]} · {d['title']} ({d['created_at'][:10]})" for d in old[:40]] or ["Aucun."]}])
    r.out["controle_documentaire"] = {"pending": len(pend), "old": len(old), "rate": rate}


PHASE_DAYS = 1.5  # jours-consultant indicatifs par tâche de feuille de route restante


def workload() -> list[dict]:
    names = _names()
    ntask = sum(len(ph["tasks"]) for ph in engine.ROADMAP)
    out = []
    for p in store.list_projects():
        if p["client_id"] not in names or p["client_id"] == CABINET_ID:
            continue
        left = ntask - sum(1 for v in p["progress"].values() if v)
        out.append({"client": names[p["client_id"]], "standard": p["standard"], "tasks_left": left, "days": round(left * PHASE_DAYS, 1)})
    return sorted(out, key=lambda x: -x["days"])


def agent_charge(r) -> None:
    w = workload()
    total = round(sum(x["days"] for x in w), 1)
    cap = float(store.get_setting("ops.capacity") or 15)  # jours-consultant disponibles par mois
    months = round(total / cap, 1) if cap else 0
    r.log(f"Charge : {total} jours-consultant restants sur {len(w)} projet(s), soit {months} mois à {cap:g} j/mois.", "warn" if months > 6 else "ok")
    _doc(r, f"Plan de charge — {_today()}", [
        {"heading": "En bref", "paragraphs": [f"Reste à faire estimé : {total} jours-consultant ({PHASE_DAYS:g} j par tâche de feuille de route restante). "
                                              f"Avec {cap:g} jours disponibles par mois (réglable dans Kapsi Ops), le carnet représente {months} mois de travail."]},
        {"heading": "Par projet", "table": {"columns": ["Client", "Norme", "Tâches restantes", "Jours estimés"], "rows": [[x["client"], x["standard"], x["tasks_left"], x["days"]] for x in w]}},
        {"heading": "Avertissement", "paragraphs": ["Estimation indicative à ajuster par le responsable du cabinet selon la taille et la maturité de chaque client."]}])
    r.out["charge"] = {"days": total, "months": months}


VEILLE = [
    ("ISO 9001", "Révision ISO 9001:2026 en cours de publication : planifier la transition (agent Responsable qualité, livrable Transition 2026). Éléments à vérifier contre le texte publié."),
    ("ISO 21001", "ISO 21001:2025 publiée en juillet 2025 : nouvelles exigences 5.1.3, 8.5.5 et 8.7 ; transition de trois ans (à confirmer avec l'organisme)."),
    ("ISO 27001", "Transition vers ISO/IEC 27001:2022 terminée (certificats 2013 expirés fin octobre 2025) : vérifier que chaque DdA porte sur les 93 mesures."),
    ("ISO 14001", "Révision de l'ISO 14001 en cours (publication attendue en 2026, à vérifier) : surveiller les changements sur le cycle de vie et le climat."),
    ("*", "Amendement « changement climatique » de 2024 à toutes les normes de systèmes de management (4.1 et 4.2) : vérifier que le contexte le prend en compte."),
]


def agent_veille(r) -> None:
    names = _names()
    by_std: dict[str, list] = {}
    for p in store.list_projects():
        if p["client_id"] in names and p["client_id"] != CABINET_ID:
            by_std.setdefault(p["standard"], []).append(names[p["client_id"]])
    rows = []
    for std, note in VEILLE:
        cl = sorted({n for v in by_std.values() for n in v}) if std == "*" else sorted(set(by_std.get(std, [])))
        rows.append([("Toutes normes" if std == "*" else std), note, len(cl), ", ".join(cl[:8]) + (" …" if len(cl) > 8 else "")])
    hit = sum(1 for x in rows if x[2])
    r.log(f"Veille normative : {len(VEILLE)} évolution(s) suivie(s), {hit} concernant des clients du cabinet.", "ok")
    _doc(r, f"Veille normative — {_today()}", [
        {"heading": "Évolutions et clients concernés", "table": {"columns": ["Norme", "Évolution", "Clients concernés", "Clients"], "rows": rows}},
        {"heading": "Sources", "paragraphs": ["Résumés rédigés par SmartCell à partir des annonces publiques de l'ISO et des organismes de certification ; à vérifier avant toute communication au client."]}])
    r.out["veille"] = hit


def fleet_stats(days: int = 30) -> dict:
    since = (dt.datetime.now() - dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    rows = store._rows("SELECT agent, status, created_at, finished_at FROM agent_runs WHERE created_at >= ?", (since,))
    st: dict[str, dict] = {}
    for x in rows:
        s = st.setdefault(x["agent"], {"runs": 0, "ok": 0, "fail": 0, "secs": [], "last": ""})
        s["runs"] += 1
        s["ok"] += x["status"] == "Terminé"
        s["fail"] += x["status"] == "Échec"
        s["last"] = max(s["last"], x["created_at"] or "")
        try:
            if x["finished_at"]:
                s["secs"].append((dt.datetime.fromisoformat(x["finished_at"]) - dt.datetime.fromisoformat(x["created_at"])).total_seconds())
        except ValueError:
            pass
    for s in st.values():
        s["avg_s"] = round(sum(s["secs"]) / len(s["secs"]), 1) if s["secs"] else None
        s["rate"] = round(100 * s["ok"] / (s["ok"] + s["fail"])) if s["ok"] + s["fail"] else None
        del s["secs"]
    return st


def agent_flotte(r) -> None:
    st = fleet_stats()
    cat = catalog()
    unused = [a for a in cat if a["key"] not in st]
    failing = [(k, v) for k, v in st.items() if v["fail"]]
    total = sum(v["runs"] for v in st.values())
    r.log(f"Flotte : {len(cat)} agents, {total} exécution(s) sur 30 jours, {len(failing)} agent(s) en échec, {len(unused)} non utilisé(s) sur la période.", "warn" if failing else "ok")
    nm = {a["key"]: a["name"] for a in cat}
    _doc(r, f"Santé de la flotte d'agents — {_today()}", [
        {"heading": "En bref", "paragraphs": [f"{len(cat)} agents en service dans {len(TEAMS)} équipes. {total} exécution(s) sur 30 jours ; {len(failing)} agent(s) avec au moins un échec ; {len(unused)} agent(s) non utilisés sur la période."]},
        {"heading": "Activité par agent (30 jours)", "table": {"columns": ["Agent", "Exécutions", "Réussite", "Échecs", "Durée moyenne", "Dernière"],
                                                               "rows": [[nm.get(k, k), v["runs"], f"{v['rate']} %" if v["rate"] is not None else "—", v["fail"], f"{v['avg_s']} s" if v["avg_s"] is not None else "—", v["last"][:16]]
                                                                        for k, v in sorted(st.items(), key=lambda x: -x[1]["runs"])]}} if st else {"heading": "Activité par agent (30 jours)", "paragraphs": ["Aucune exécution sur la période."]},
        {"heading": "Agents en échec : ouvrir le journal de l'exécution", "bullets": [f"{nm.get(k, k)} : {v['fail']} échec(s)" for k, v in failing] or ["Aucun."]},
        {"heading": "Agents non utilisés", "bullets": [f"{a['name']} ({a['team_name']})" for a in unused[:52]] or ["Tous les agents ont travaillé."]}])
    r.out["flotte"] = {"runs": total, "failing": len(failing), "unused": len(unused)}


def security_checks() -> list[tuple[str, str]]:
    out = []
    s = store.get_settings()
    prov = s.get("provider") or os.getenv("KAPSI_BACKEND") or "none"
    if PRESETS.get(prov, {}).get("cloud"):
        out.append(("alerte", f"Moteur d'IA en ligne ({PRESETS[prov]['label']}) : des données clients quittent le serveur. Préférer Ollama (local) pour les dossiers confidentiels."))
    else:
        out.append(("ok", "Moteur d'IA local ou désactivé : aucune donnée client n'est envoyée en ligne."))
    out.append(("ok", "Jeton d'accès configuré (KAPSI_TOKEN).") if os.getenv("KAPSI_TOKEN") else
               ("alerte", "Aucun jeton d'accès (KAPSI_TOKEN) : toute personne du réseau local peut ouvrir Kapsi-Q."))
    roots = files.roots()
    w = [x for x in roots if x["write"]]
    out.append(("info", f"{len(roots)} dossier(s) autorisé(s), dont {len(w)} en écriture (sous-dossier Kapsi-Q uniquement)."))
    for x in roots:
        if not x["exists"]:
            out.append(("alerte", f"Dossier autorisé introuvable : {x['path']}."))
    db = store.DB_PATH
    if db.exists():
        out.append(("info", f"Base locale : {round(db.stat().st_size / 1048576, 1)} Mo. Sauvegarder régulièrement (sauvegarder.bat)."))
    return out


def agent_securite(r) -> None:
    ch = security_checks()
    al = [m for lv, m in ch if lv == "alerte"]
    r.log(f"Sécurité et données : {len(ch)} contrôle(s), {len(al)} point(s) à corriger.", "warn" if al else "ok")
    _doc(r, f"Sécurité et protection des données — {_today()}", [
        {"heading": "Contrôles", "table": {"columns": ["Niveau", "Constat"], "rows": [[{"alerte": "À corriger", "ok": "Conforme", "info": "Information"}[lv], m] for lv, m in ch]}},
        {"heading": "Rappel", "bullets": ["Ne pas exposer le port 8000 sur Internet : VPN ou reverse proxy HTTPS", "Les clés API ne sont jamais renvoyées au navigateur",
                                          "Les agents n'écrivent que dans le sous-dossier Kapsi-Q et n'écrasent jamais un fichier"]}])
    r.out["securite"] = len(al)


def agent_hygiene(r) -> None:
    clients = [c for c in _clients() if c["id"] != CABINET_ID]
    projs = store.list_projects()
    no_proj = [c for c in clients if not any(p["client_id"] == c["id"] for p in projs)]
    no_gap = [p for p in projs if p["client_id"] in {c["id"] for c in clients} and not store.get_gap(p["client_id"], p["standard"])]
    seen: dict[str, list] = {}
    for c in clients:
        seen.setdefault(re.sub(r"\W+", "", c["name"].lower()), []).append(c["name"])
    dup = [v for v in seen.values() if len(v) > 1]
    stuck = store._rows("SELECT id, agent, created_at FROM agent_runs WHERE status='En cours' AND created_at < ?", ((dt.datetime.now() - dt.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),))
    no_contact = [c for c in clients if not (c.get("contact") or "").strip()]
    n = len(no_proj) + len(no_gap) + len(dup) + len(stuck)
    r.log(f"Hygiène des données : {n} point(s) à examiner (rien n'est modifié ni supprimé).", "warn" if n else "ok")
    names = {c["id"]: c["name"] for c in clients}
    _doc(r, f"Hygiène des données — {_today()}", [
        {"heading": "Constats", "table": {"columns": ["Contrôle", "Nombre", "Exemples"], "rows": [
            ["Clients sans projet", len(no_proj), ", ".join(c["name"] for c in no_proj[:5])],
            ["Projets sans diagnostic", len(no_gap), ", ".join(f"{names.get(p['client_id'], '?')} · {p['standard']}" for p in no_gap[:5])],
            ["Doublons probables de clients", len(dup), " ; ".join(" = ".join(v) for v in dup[:5])],
            ["Exécutions bloquées « En cours » depuis plus d'une heure", len(stuck), ", ".join(f"n° {x['id']} ({x['agent']})" for x in stuck[:5])],
            ["Clients sans contact", len(no_contact), ", ".join(c["name"] for c in no_contact[:5])]]}},
        {"heading": "Mandat", "paragraphs": ["L'agent signale ; il ne modifie, ne fusionne et ne supprime aucune donnée. Les corrections sont faites par une personne."]}])
    r.out["hygiene"] = n


def agent_affaires(r) -> None:
    names = _names()
    projs = [p for p in store.list_projects() if p["client_id"] in names and p["client_id"] != CABINET_ID]
    by: dict[int, set] = {}
    for p in projs:
        by.setdefault(p["client_id"], set()).add(p["standard"])
    opp = []
    for cid, stds in by.items():
        if "ISO 9001" in stds and not {"ISO 14001", "ISO 45001"} & stds:
            opp.append((names[cid], "Système intégré QSE", "Client ISO 9001 : proposer ISO 14001 et ISO 45001 en système intégré (matrice fournie par Kapsi-Q)."))
        if "ISO 27001" in stds and "ISO 42001" not in stds:
            opp.append((names[cid], "ISO 42001", "Client ISO 27001 : proposer le système de management de l'IA si l'organisme développe ou utilise de l'IA."))
        if "ISO 9001" in stds and "ISO 50001" not in stds and re.search(r"industr|fabric|métal|usine|textile|plast|agro", (store.get_client(cid) or {}).get("sector") or "", re.I):
            opp.append((names[cid], "ISO 50001", "Site industriel : proposer un système de management de l'énergie."))
        for s in stds:
            k = agents.readiness(cid, s)
            if k["score"] >= 85:
                opp.append((names[cid], f"Audit de certification {s}", f"Indice {k['score']}/100 : proposer l'accompagnement à l'audit de certification."))
            elif 60 <= k["score"] < 85:
                opp.append((names[cid], f"Audit à blanc {s}", f"Indice {k['score']}/100 : proposer un audit à blanc avant la certification."))
    for x in cycles():
        if x["days"] <= 120:
            opp.append((x["client"], f"{x['step']} {x['standard']}", f"Échéance indicative le {x['due']} : proposer la préparation."))
    r.log(f"Chargé d'affaires : {len(opp)} opportunité(s) commerciale(s) repérée(s).", "ok")
    _doc(r, f"Opportunités commerciales — {_today()}", [
        {"heading": "Opportunités", "table": {"columns": ["Client", "Offre", "Pourquoi"], "rows": [list(o) for o in opp]}} if opp else {"heading": "Opportunités", "paragraphs": ["Aucune opportunité repérée."]},
        {"heading": "Avertissement", "paragraphs": ["Pistes à qualifier par le responsable commercial ; aucune proposition n'est envoyée au client par l'agent."]}])
    r.out["affaires"] = len(opp)


def alerts() -> list[dict]:
    """Toutes les alertes du cabinet, consolidées."""
    names = _names()
    today = _today()
    out = []
    for a in store.list_actions():
        if a["client_id"] in names and a["status"] != "Clôturée" and a["due"] and a["due"] < today:
            out.append({"level": "alerte", "domain": "Actions", "client": names[a["client_id"]], "message": f"Action échue le {a['due']} : {(a['action'] or a['finding'] or '')[:110]}", "who": a["owner"] or "Non désigné"})
    for d in store.list_documents():
        cd = _date(d["created_at"])
        if d["client_id"] in names and d["status"] != "Validé" and cd and (dt.date.today() - cd).days > 14:
            out.append({"level": "info", "domain": "Documents", "client": names[d["client_id"]], "message": f"À valider depuis le {d['created_at'][:10]} : {d['title']}", "who": "Consultant en charge"})
    try:
        for p in store._rows("SELECT client_id, process, message FROM p_alerts WHERE status='Nouvelle' AND level='alerte'"):
            if p["client_id"] in names:
                out.append({"level": "alerte", "domain": f"Pilote IA {p['process']}", "client": names[p["client_id"]], "message": p["message"], "who": "Pilote du processus"})
    except Exception:  # table absente si le module Campus n'est pas chargé
        pass
    since = (dt.datetime.now() - dt.timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    for x in store._rows("SELECT id, client_id, agent FROM agent_runs WHERE status='Échec' AND created_at >= ?", (since,)):
        out.append({"level": "alerte", "domain": "Agents", "client": names.get(x["client_id"], "?"), "message": f"Échec de l'agent {agents.AGENTS.get(x['agent'], (x['agent'],))[0]} (exécution n° {x['id']})", "who": "Administrateur Kapsi-Q", "run_id": x["id"]})
    for x in cycles():
        if x["days"] <= 90:
            out.append({"level": "alerte", "domain": "Certification", "client": x["client"], "message": f"{x['step']} {x['standard']} : échéance indicative le {x['due']} ({x['days']} j)", "who": "Consultant en charge"})
    for a in store.list_audits():
        d = _date(a["date"])
        if a["client_id"] in names and d and 0 <= (d - dt.date.today()).days <= 14:
            out.append({"level": "info", "domain": "Audits", "client": names[a["client_id"]], "message": f"{engine.AUDIT_TYPES.get(a['type'], a['type'])} le {a['date']} ({', '.join(a['standards'])})", "who": a["lead_auditor"] or "À désigner"})
    return sorted(out, key=lambda x: (x["level"] != "alerte", x["domain"], x["client"]))


def agent_alertes(r) -> None:
    al = alerts()
    hi = [a for a in al if a["level"] == "alerte"]
    dom: dict[str, int] = {}
    for a in al:
        dom[a["domain"]] = dom.get(a["domain"], 0) + 1
    r.log(f"Centre d'alertes : {len(al)} alerte(s) consolidée(s), dont {len(hi)} à traiter en priorité.", "warn" if hi else "ok")
    _doc(r, f"Alertes du cabinet — {_today()}", [
        {"heading": "Par domaine", "table": {"columns": ["Domaine", "Alertes"], "rows": sorted(([k, v] for k, v in dom.items()), key=lambda x: -x[1])}} if dom else {"heading": "Par domaine", "paragraphs": ["Aucune alerte."]},
        {"heading": "Prioritaires", "table": {"columns": ["Domaine", "Client", "Constat", "Qui relancer"], "rows": [[a["domain"], a["client"], a["message"], a["who"]] for a in hi[:80]]}} if hi else {"heading": "Prioritaires", "paragraphs": ["Aucune."]}])
    r.out["alertes"] = {"total": len(al), "high": len(hi)}


def overview() -> dict:
    names = _names()
    docs = [d for d in store.list_documents() if d["client_id"] in names]
    st = fleet_stats()
    runs = sum(v["runs"] for v in st.values())
    ok = sum(v["ok"] for v in st.values()); fail = sum(v["fail"] for v in st.values())
    since = (dt.date.today() - dt.timedelta(days=13)).isoformat()
    per_day = {(dt.date.today() - dt.timedelta(days=i)).isoformat(): 0 for i in range(13, -1, -1)}
    for x in store._rows("SELECT substr(created_at,1,10) d, COUNT(*) n FROM agent_runs WHERE created_at >= ? GROUP BY d", (since,)):
        if x["d"] in per_day:
            per_day[x["d"]] = x["n"]
    al = alerts()
    cat = catalog(st)
    return {"agents": len(cat), "teams": [{"key": t, "name": n, "desc": d, "count": sum(1 for a in cat if a["team"] == t),
                                           "runs": sum(a["runs"] for a in cat if a["team"] == t)} for t, n, d in TEAMS],
            "runs_30d": runs, "success": round(100 * ok / (ok + fail)) if ok + fail else None, "failures": fail,
            "running": store._one("SELECT COUNT(*) n FROM agent_runs WHERE status='En cours'")["n"],
            "to_validate": sum(1 for d in docs if d["status"] != "Validé"), "alerts": len(al), "alerts_high": sum(1 for a in al if a["level"] == "alerte"),
            "per_day": per_day, "clients": len([c for c in _clients() if c["id"] != CABINET_ID]), "projects": len(portfolio()),
            "auto": auto(), "capacity": float(store.get_setting("ops.capacity") or 15), "cabinet": cabinet_name(),
            "rights": RIGHTS, "forbidden": FORBIDDEN}


def agent_rapport(r) -> None:
    o = overview()
    p = portfolio()
    late = [a for a in store.list_actions() if a["client_id"] in _names() and a["status"] != "Clôturée" and a["due"] and a["due"] < _today()]
    r.log(f"Rapport hebdomadaire : {o['clients']} client(s), {o['projects']} projet(s), {o['runs_30d']} exécution(s) d'agents sur 30 jours.", "ok")
    _doc(r, f"Rapport hebdomadaire du cabinet — semaine {dt.date.today().isocalendar()[1]}", [
        {"heading": "Chiffres clés", "table": {"columns": ["Indicateur", "Valeur"], "rows": [
            ["Clients", o["clients"]], ["Projets de mise en place", o["projects"]], ["Indice de préparation moyen", f"{round(sum(x['score'] for x in p) / len(p)) if p else 0}/100"],
            ["Projets prêts pour la certification (≥ 85)", sum(1 for x in p if x["score"] >= 85)], ["Documents à valider", o["to_validate"]], ["Actions en retard", len(late)],
            ["Alertes prioritaires", o["alerts_high"]], ["Agents en service", o["agents"]], ["Exécutions d'agents (30 jours)", o["runs_30d"]],
            ["Taux de réussite des agents", f"{o['success']} %" if o["success"] is not None else "—"]]}},
        {"heading": "Activité des équipes d'agents", "table": {"columns": ["Équipe", "Agents", "Exécutions (30 j)"], "rows": [[t["name"], t["count"], t["runs"]] for t in o["teams"]]}},
        {"heading": "Les trois projets à suivre de près", "bullets": [f"{x['client']} · {x['standard']} : {x['score']}/100, {x['overdue']} action(s) en retard" for x in p[:3]] or ["Aucun projet."]}])
    r.out["rapport"] = True


def agent_superviseur(r) -> None:
    for key in OPS_ORDER:
        if key == "ops_superviseur":
            continue
        r.log(f"— {agents.AGENTS[key][0]} —", "step")
        try:
            agents.AGENTS[key][2](r)
        except Exception as e:  # un agent en échec n'arrête pas la tournée
            r.log(f"{agents.AGENTS[key][0]} : erreur {type(e).__name__} : {e}", "error")
    r.log(f"Tournée Ops terminée : {len(OPS_ORDER) - 1} agents passés, {len(r.out['documents'])} document(s) à valider.", "ok")


OPS_AGENTS = {
    "ops_superviseur": ("Superviseur Ops", "Chef d'orchestre : fait passer les 13 agents d'opérations du cabinet et rassemble leurs documents.", agent_superviseur),
    "ops_portefeuille": ("Analyste portefeuille", "Indice de préparation de chaque projet, classement par risque, projets à arbitrer.", agent_portefeuille),
    "ops_cycles": ("Gardien des cycles de certification", "Surveillances à 12 et 24 mois, renouvellement à 36 mois : échéances de chaque client certifié.", agent_cycles),
    "ops_planning": ("Planificateur des audits", "Audits des 60 prochains jours, conflits d'auditeurs, projets sans audit interne.", agent_planning),
    "ops_relances": ("Relanceur", "Actions et formations en retard de tous les clients, regroupées par responsable.", agent_relances),
    "ops_documents": ("Contrôleur documentaire", "Documents à valider, ancienneté, taux de validation par client.", agent_documents),
    "ops_charge": ("Gestionnaire de charge", "Reste à faire en jours-consultant et mois de carnet de commandes.", agent_charge),
    "ops_veille": ("Veille normative", "Révisions et transitions des normes, et clients concernés.", agent_veille),
    "ops_flotte": ("Contrôleur de la flotte", "Activité, réussite, durée et échecs de chacun des 52 agents.", agent_flotte),
    "ops_securite": ("Délégué sécurité et données", "Moteur d'IA, jeton d'accès, dossiers autorisés, base locale.", agent_securite),
    "ops_hygiene": ("Hygiène des données", "Clients sans projet, projets sans diagnostic, doublons, exécutions bloquées.", agent_hygiene),
    "ops_affaires": ("Chargé d'affaires", "Opportunités : système intégré, nouvelles normes, audits à blanc, surveillances.", agent_affaires),
    "ops_alertes": ("Centre d'alertes", "Toutes les alertes du cabinet consolidées : actions, documents, pilotes IA, agents, certifications, audits.", agent_alertes),
    "ops_rapport": ("Rapport hebdomadaire", "Synthèse de la semaine pour la réunion du cabinet.", agent_rapport),
}
OPS_ORDER = list(OPS_AGENTS)

agents.AGENTS.update(OPS_AGENTS)
for _k, _s in EXPERT_KEYS.items():
    agents.AGENTS[_k] = (EXPERTS[_s][0], f"Note d'expertise {_s} : exigences propres à la norme, documents clés, points de vigilance ; ouvre les actions sur les non-conformités.",
                         (lambda std: lambda r: run_expert(r, std))(_s))
agents.FIXED_STD.update(EXPERT_KEYS)

# ======================================================================= équipes et catalogue
TEAMS = [
    ("mise_en_place", "Mise en place ISO", "Le travail d'un responsable qualité et d'un auditeur interne, client par client."),
    ("experts", "Experts normes", "Un expert par norme : exigences propres, documents clés, points de vigilance."),
    ("campus", "Campus et SMOE", "Gestion d'établissement ISO 21001 : demandes, maintenance, réclamations, processus."),
    ("pilotes", "Pilotes IA", "Un co-pilote par processus du SMOE, au mandat limité."),
    ("ops", "Opérations du cabinet", "Tout le cabinet : portefeuille, cycles, planning, relances, flotte, sécurité, affaires."),
]


def team_of(key: str) -> str:
    if key.startswith("ops_"):
        return "ops"
    if key.startswith("expert_"):
        return "experts"
    if key.startswith("pia_"):
        return "pilotes"
    if key.startswith(("campus_", "smoe_")):
        return "campus"
    return "mise_en_place"


def scope_of(key: str) -> str:
    return "cabinet" if key.startswith("ops_") else "client"


def catalog(st: dict | None = None) -> list[dict]:
    st = fleet_stats() if st is None else st
    tn = {t: n for t, n, _ in TEAMS}
    return [{"key": k, "name": v[0], "desc": v[1], "team": team_of(k), "team_name": tn[team_of(k)], "scope": scope_of(k),
             "standard": agents.FIXED_STD.get(k) or ("ISO 21001" if team_of(k) in ("campus", "pilotes") else None),
             "runs": st.get(k, {}).get("runs", 0), "rate": st.get(k, {}).get("rate"), "fail": st.get(k, {}).get("fail", 0),
             "avg_s": st.get(k, {}).get("avg_s"), "last": st.get(k, {}).get("last") or None}
            for k, v in sorted(agents.AGENTS.items(), key=lambda kv: [t for t, _, _ in TEAMS].index(team_of(kv[0])))]


def start(key: str) -> int:
    if key not in OPS_AGENTS:
        raise ValueError("Agent d'opérations inconnu")
    return agents.start(CABINET_ID, key, CABINET_STD)


# ======================================================================= réglages et passage automatique
def auto() -> str:
    return store.get_setting("ops.auto") or "off"


def set_settings(d: dict) -> None:
    if "auto" in d:
        if d["auto"] not in ("off", "quotidien", "hebdomadaire"):
            raise ValueError("Mode inconnu")
        store.set_setting("ops.auto", d["auto"])
    if "capacity" in d:
        v = float(d["capacity"])
        if not 1 <= v <= 1000:
            raise ValueError("Capacité entre 1 et 1000 jours par mois")
        store.set_setting("ops.capacity", f"{v:g}")
    if "cabinet" in d:
        name = str(d["cabinet"]).strip()[:120]
        if not name:
            raise ValueError("Nom du cabinet vide")
        store.set_setting("ops.cabinet", name)


def _due(mode: str, now: dt.datetime) -> bool:
    if mode == "off" or now.hour < 7 or (mode == "hebdomadaire" and now.weekday() != 0):
        return False
    return (store.get_setting("ops.autolast") or "") < now.date().isoformat()


def scheduler_loop(stop: threading.Event, every: int = 600) -> None:
    while not stop.wait(every):
        try:
            now = dt.datetime.now()
            if _due(auto(), now):
                store.set_setting("ops.autolast", now.date().isoformat())
                start("ops_superviseur")
        except Exception:  # le planificateur ne doit jamais arrêter le serveur
            time.sleep(5)


_stop = threading.Event()


def start_scheduler() -> None:
    threading.Thread(target=scheduler_loop, args=(_stop,), daemon=True).start()

