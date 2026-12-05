"""Revue documentaire Kapsi-Q (2.6) : analyse d'un document du client (procédure, manuel, politique…)
contre les exigences d'une norme ISO, clause par clause, avec citation exacte des passages.

Principes :
  - fonctionne hors ligne (indices de détection, sans IA) ; l'IA connectée, si elle existe,
    ne fait que proposer une rédaction pour les écarts ;
  - lit les documents en français, en anglais et en arabe ; rapport en français ou en arabe ;
  - une détection par mots-clés indique ce que le document *traite*, pas ce qui est *appliqué* :
    le rapport est une aide à la revue, à valider par le consultant ou l'auditeur.
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import json
import re
import tempfile
import unicodedata
from pathlib import Path

from . import engine, files, store
from .llm import llm

KNOW = json.loads((Path(__file__).parent / "knowledge" / "doc_review.json").read_text(encoding="utf-8"))
MAX_UPLOAD = 15 * 1024 * 1024
SCOPES = ("auto", "system", "procedure")
LANGS = ("fr", "ar")
STOP = set("""avec dans pour sont leur leurs cette celle ceux elles entre être etre faire comme ainsi aussi
toute toutes tous tout plus moins selon chaque autre autres sous vers depuis lors afin dont quand that with from
this these those their have which shall should être organisme systeme management exigences norme""".split())

L = {
    "fr": {
        "title": "Revue documentaire {std} — {name}",
        "summary": "Synthèse", "structure": "Structure du document", "clauses": "Analyse par clause",
        "transition": "Transition ISO 9001:2026", "gaps": "Écarts à traiter en priorité", "limits": "Limites de l'analyse",
        "status": {"covered": "Traitée", "partial": "Partielle", "missing": "Non traitée"},
        "present": "Présent", "absent": "Absent",
        "cols_clause": ["Clause", "Exigence", "Statut", "Passage cité", "Action proposée"],
        "cols_struct": ["Élément", "Statut", "Passage cité"],
        "cols_tr": ["Clause", "Évolution 2026", "Statut", "Action proposée"],
        "scope": {"system": "système complet (manuel ou ensemble documentaire)", "procedure": "document unitaire (procédure, instruction, politique)"},
        "intro": "Fichier « {file} » · {words} mots · langue détectée : {lang} · périmètre analysé : {scope}.",
        "score_sys": "Couverture des exigences : {score} % ({c} traitées, {p} partielles, {m} non traitées sur {n}).",
        "score_proc": "Complétude du document : {score} % des éléments attendus d'une procédure ; {t} clauses de la norme sont abordées, dont {c} de façon complète.",
        "none": "Aucun écart prioritaire détecté. Vérifier sur le terrain que le document est appliqué.",
        "limits_txt": ["Analyse automatique par indices de détection (français, anglais, arabe) : elle repère ce que le document traite, pas ce qui est réellement appliqué.",
                       "Un passage cité peut être hors sujet : chaque statut est une proposition à confirmer par le consultant ou l'auditeur.",
                       "Les clauses sont désignées par leur numéro et un intitulé de travail ; se référer au texte officiel de la norme acheté par le cabinet."],
        "footer": "Revue documentaire produite par Kapsi-Q (SmartCell), à valider par une personne compétente avant diffusion.",
        "langs": {"ar": "arabe", "fr": "français", "en": "anglais"},
        "ai_prefix": "Proposition de rédaction : ",
        "action_src": "Revue documentaire",
    },
    "ar": {
        "title": "المراجعة الوثائقية {std} — {name}",
        "summary": "الملخص", "structure": "بنية الوثيقة", "clauses": "التحليل حسب البند",
        "transition": "الانتقال إلى ISO 9001:2026", "gaps": "الفجوات ذات الأولوية", "limits": "حدود التحليل",
        "status": {"covered": "مُعالَج", "partial": "جزئي", "missing": "غير مُعالَج"},
        "present": "موجود", "absent": "غير موجود",
        "cols_clause": ["البند", "المتطلب", "الحالة", "المقطع المقتبس", "الإجراء المقترح"],
        "cols_struct": ["العنصر", "الحالة", "المقطع المقتبس"],
        "cols_tr": ["البند", "مستجدات 2026", "الحالة", "الإجراء المقترح"],
        "scope": {"system": "النظام كاملاً (دليل أو مجموعة وثائق)", "procedure": "وثيقة واحدة (إجراء، تعليمات عمل، سياسة)"},
        "intro": "الملف «{file}» · {words} كلمة · اللغة المكتشفة: {lang} · نطاق التحليل: {scope}.",
        "score_sys": "نسبة تغطية المتطلبات: {score}% ({c} مُعالَجة، {p} جزئية، {m} غير مُعالَجة من أصل {n}).",
        "score_proc": "اكتمال الوثيقة: {score}% من العناصر المنتظرة في الإجراء؛ تتناول الوثيقة {t} بندًا من المواصفة، منها {c} بشكل كامل.",
        "none": "لم يتم رصد فجوات ذات أولوية. يجب التحقق ميدانيًا من تطبيق الوثيقة.",
        "limits_txt": ["تحليل آلي يعتمد على مؤشرات لغوية (بالعربية والفرنسية والإنجليزية): يرصد ما تتناوله الوثيقة، لا ما يُطبَّق فعليًا.",
                       "قد يكون المقطع المقتبس خارج الموضوع: كل حالة هي اقتراح يؤكده الاستشاري أو المدقق.",
                       "يُشار إلى البنود برقمها وعنوان عمل؛ يُرجع إلى النص الرسمي للمواصفة الذي يقتنيه المكتب."],
        "footer": "مراجعة وثائقية أعدّها Kapsi-Q (SmartCell)، تُعتمد من شخص مختص قبل النشر.",
        "langs": {"ar": "العربية", "fr": "الفرنسية", "en": "الإنجليزية"},
        "ai_prefix": "صياغة مقترحة: ",
        "action_src": "Revue documentaire",
    },
}


# ------------------------------------------------------------ normalisation
def norm(s: str) -> str:
    """Minuscules, sans accents ni signes diacritiques arabes ; alif, ta marbuta et alif maqsura unifiés."""
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("ـ", "").replace("ة", "ه").replace("ى", "ي").replace("’", "'").replace("ʼ", "'")
    return re.sub(r"\s+", " ", s)


def _is_latin(sig: str) -> bool:
    return bool(re.search(r"[a-z0-9]", sig))


def _pattern(sig: str) -> re.Pattern:
    s = re.escape(norm(sig))
    # Latin : début de mot (les racines comme « fournisseur » couvrent les pluriels) ; arabe : sous-chaîne
    return re.compile(r"(?<![a-z0-9])" + s if _is_latin(norm(sig)) else s)


def _signals(entry: dict) -> list[tuple[str, re.Pattern]]:
    out, seen = [], set()
    for k in ("fr", "en", "arw"):
        for sig in entry.get(k, []):
            n = norm(sig)
            if n and n not in seen:
                seen.add(n)
                out.append((sig, _pattern(sig)))
    return out


def _derived(cl: dict) -> list[str]:
    """Indices tirés de l'intitulé, du résumé et des preuves d'une clause (pour les normes autres que 9001)."""
    txt = " ".join([cl.get("title", ""), cl.get("summary", ""), *cl.get("evidence", [])])
    words = [w for w in re.findall(r"[a-zà-öø-ÿ']{6,}", txt.lower()) if norm(w) not in STOP]
    return list(dict.fromkeys(words))[:8]


def detect_lang(text: str) -> str:
    ar = len(re.findall(r"[؀-ۿ]", text))
    lat = len(re.findall(r"[A-Za-zÀ-ÿ]", text))
    if ar > lat:
        return "ar"
    t = " " + norm(text[:6000]) + " "
    fr = sum(t.count(w) for w in (" le ", " la ", " les ", " des ", " est ", " et "))
    en = sum(t.count(w) for w in (" the ", " and ", " is ", " of ", " to "))
    return "fr" if fr >= en else "en"


def segments(text: str) -> list[str]:
    """Découpe en phrases (y compris ponctuation arabe), en gardant le texte d'origine pour la citation."""
    out = []
    for para in re.split(r"\n+", text):
        para = para.strip()
        if not para:
            continue
        for s in re.split(r"(?<=[.!?؟;؛])\s+", para):
            s = s.strip(" \t-•·")
            if len(s) >= 3:
                out.append(s)
    return out


def _cite(s: str, n: int = 240) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return "«" + (s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…") + "»"


def _match(sigs: list[tuple[str, re.Pattern]], segs_n: list[str], segs: list[str]) -> dict:
    found, by_seg = set(), {}
    for i, sn in enumerate(segs_n):
        for raw, pat in sigs:
            if pat.search(sn):
                found.add(norm(raw))
                by_seg.setdefault(i, set()).add(norm(raw))
    best = sorted(by_seg.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:2]
    return {"distinct": len(found), "signals": sorted(found), "passages": [segs[i] for i, _ in sorted(best)]}


def _status(distinct: int) -> str:
    return "covered" if distinct >= 2 else "partial" if distinct == 1 else "missing"


# ------------------------------------------------------------------ analyse
def analyse(text: str, std: str, scope: str = "auto") -> dict:
    """Résultat brut (sans mise en forme) : utilisé par le rapport et par les tests."""
    if std not in engine.STANDARDS:
        raise KeyError(std)
    segs = segments(text)
    segs_n = [norm(s) for s in segs]
    res = []
    for cl in engine.clauses(std):
        k = KNOW["clauses"].get(cl["id"], {})
        sigs = _signals(k)
        if std != "ISO 9001" or not k:
            extra = [(w, _pattern(w)) for w in _derived(cl)]
            sigs += [x for x in extra if norm(x[0]) not in {norm(s) for s, _ in sigs}]
        m = _match(sigs, segs_n, segs)
        res.append({"id": cl["id"], "title": cl["title"], "title_ar": k.get("ar", ""),
                    "status": _status(m["distinct"]), **m,
                    "fix_fr": k.get("fix_fr") or ("Traiter l'exigence : " + cl.get("summary", cl["title"])),
                    "fix_ar": k.get("fix_ar", "")})
    struct = []
    for e in KNOW["structure"]:
        m = _match(_signals(e), segs_n, segs)
        struct.append({"key": e["key"], "fr_label": e["fr_label"], "ar_label": e["ar_label"], "present": m["distinct"] >= 1, **m})
    trans = []
    if std == "ISO 9001":
        for t in KNOW["transition_2026"]:
            m = _match(_signals(t), segs_n, segs)
            trans.append({**{k: t[k] for k in ("clause", "fr_label", "ar_label", "fix_fr", "fix_ar")}, "present": m["distinct"] >= 1, **m})
    if scope not in SCOPES:
        raise ValueError(scope)
    # Dans une procédure, les rubriques du document (objet, domaine, responsabilités…) ne prouvent pas une clause :
    # une clause détectée seulement par ces rubriques est marquée « structure » et sortie de l'analyse par clause.
    struct_sigs = {norm(x) for e in KNOW["structure"] for k in ("fr", "en", "arw") for x in e.get(k, [])}
    for r in res:
        r["structural_only"] = bool(r["signals"]) and set(r["signals"]) <= struct_sigs
    touched = [r for r in res if r["status"] != "missing"]
    covered = [r for r in res if r["status"] == "covered"]
    if scope == "auto":
        scope = "system" if (len(covered) >= 8 or len(touched) >= 14) else "procedure"
    if scope == "procedure":
        for r in res:
            if r["structural_only"]:
                r["status"], r["passages"] = "missing", []
        touched = [r for r in res if r["status"] != "missing"]
        covered = [r for r in res if r["status"] == "covered"]
    if scope == "system":
        n = len(res)
        score = round(100 * (len(covered) + 0.5 * (len(touched) - len(covered))) / n) if n else 0
    else:
        score = round(100 * sum(s["present"] for s in struct) / len(struct))
    return {"standard": std, "scope": scope, "lang": detect_lang(text), "words": len(re.findall(r"\w+", text)),
            "segments": len(segs), "clauses": res, "structure": struct, "transition": trans, "score": score,
            "counts": {"covered": len(covered), "partial": len(touched) - len(covered), "missing": len(res) - len(touched)}}


# ------------------------------------------------------------------ rapport
def _ai_fix(r: dict, lang: str, ctx: str, std: str) -> str | None:
    if not llm.available:
        return None
    tongue = "en arabe standard" if lang == "ar" else "en français"
    prompt = (f"Tu es consultant {std}. Organisme : {ctx}. Le document analysé ne traite pas suffisamment la clause "
              f"{r['id']} ({r['title']}). Rédige {tongue}, en 3 à 5 phrases, le paragraphe à ajouter au document pour "
              f"couvrir cette exigence, sans reproduire le texte de la norme.")
    out = llm.generate(prompt, max_tokens=350)
    return out.strip() if out else None


def report(c: dict, std: str, text: str, filename: str = "document", scope: str = "auto", lang: str = "fr",
           ai: bool = True) -> tuple[dict, dict]:
    if lang not in LANGS:
        raise ValueError(lang)
    a = analyse(text, std, scope)
    t = L[lang]
    ar = lang == "ar"
    st = t["status"]

    def title_of(r):
        return (r["title_ar"] or r["title"]) if ar else r["title"]

    def fix_of(r):
        return (r["fix_ar"] or r["fix_fr"]) if ar else r["fix_fr"]

    used_ai = False
    gaps = [r for r in a["clauses"] if r["status"] != "covered" and (a["scope"] == "system" or r["status"] == "partial")]
    if ai:
        for r in gaps[:5]:
            s = _ai_fix(r, lang, engine._ctx(c), std)
            if s:
                r["ai_fix"] = s
                used_ai = True

    rows = [r for r in a["clauses"] if a["scope"] == "system" or r["status"] != "missing"]
    clause_rows = [[r["id"], title_of(r), st[r["status"]],
                    "\n".join(_cite(p) for p in r["passages"]) or "—",
                    (t["ai_prefix"] + r["ai_fix"]) if r.get("ai_fix") else ("—" if r["status"] == "covered" else fix_of(r))]
                   for r in rows]
    k = a["counts"]
    intro = t["intro"].format(file=filename, words=a["words"], lang=t["langs"].get(a["lang"], a["lang"]), scope=t["scope"][a["scope"]])
    if a["scope"] == "system":
        score_txt = t["score_sys"].format(score=a["score"], c=k["covered"], p=k["partial"], m=k["missing"], n=len(a["clauses"]))
        chart = {st["covered"]: k["covered"], st["partial"]: k["partial"], st["missing"]: k["missing"]}
        colors = ["#2e8b57", "#d08b00", "#c0392b"]
    else:
        score_txt = t["score_proc"].format(score=a["score"], t=k["covered"] + k["partial"], c=k["covered"])
        chart = {t["present"]: sum(s["present"] for s in a["structure"]), t["absent"]: sum(not s["present"] for s in a["structure"])}
        colors = ["#2e8b57", "#c0392b"]
    sections = [{"heading": t["summary"], "score": a["score"], "paragraphs": [intro, score_txt], "chart": {"type": "bar", "data": chart, "colors": colors}}]
    if a["scope"] == "procedure":
        sections.append({"heading": t["structure"], "table": {"columns": t["cols_struct"], "rows": [
            [s["ar_label"] if ar else s["fr_label"], t["present"] if s["present"] else t["absent"],
             _cite(s["passages"][0], 160) if s["passages"] else "—"] for s in a["structure"]]}})
    sections.append({"heading": t["clauses"], "table": {"columns": t["cols_clause"], "rows": clause_rows}})
    if a["transition"]:
        sections.append({"heading": t["transition"], "table": {"columns": t["cols_tr"], "rows": [
            [x["clause"], x["ar_label"] if ar else x["fr_label"], t["present"] if x["present"] else t["absent"],
             "—" if x["present"] else (x["fix_ar"] if ar else x["fix_fr"])] for x in a["transition"]]}})
    prio = [f"{r['id']} — {title_of(r)} : {fix_of(r)}" for r in gaps[:8]]
    if a["scope"] == "procedure":
        prio = [f"{s['ar_label'] if ar else s['fr_label']} : {t['absent']}" for s in a["structure"] if not s["present"]] + prio
    prio += [f"{x['clause']} — {x['ar_label'] if ar else x['fr_label']} : {x['fix_ar'] if ar else x['fix_fr']}" for x in a["transition"] if not x["present"]]
    sections.append({"heading": t["gaps"], "bullets": prio} if prio else {"heading": t["gaps"], "paragraphs": [t["none"]]})
    sections.append({"heading": t["limits"], "bullets": t["limits_txt"]})

    doc = engine._doc(t["title"].format(std=std, name=c.get("name", "")), c, sections, "doc_review", std)
    doc["footer"] = t["footer"]
    doc["ai"] = used_ai
    doc["lang"] = lang
    if ar:
        doc["dir"] = "rtl"
    doc["source_file"] = filename
    return doc, a


def open_actions(cid: int, std: str, a: dict, filename: str) -> int:
    """Ouvre une action corrective par écart (sans doublon avec une action ouverte sur la même clause)."""
    open_ = {(x["standard"], (x["clause"] or "").split(" ")[0]) for x in store.list_actions(cid) if x["status"] != "Clôturée"}
    due = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    n = 0
    for r in a["clauses"]:
        bad = r["status"] == "missing" if a["scope"] == "system" else r["status"] == "partial"
        if not bad or (std, r["id"]) in open_:
            continue
        store.add_action(cid, {"standard": std, "source": L["fr"]["action_src"], "clause": f"{r['id']} {r['title']}",
                               "finding": f"Document « {filename} » : exigence {'non traitée' if r['status'] == 'missing' else 'partiellement traitée'}",
                               "action": r["fix_fr"], "due": due, "status": "Ouverte"})
        n += 1
    return n


# ------------------------------------------------------------- lecture fichier
def text_from_upload(filename: str, content_b64: str) -> str:
    raw = base64.b64decode(content_b64, validate=False)
    if len(raw) > MAX_UPLOAD:
        raise ValueError("Fichier trop volumineux (15 Mo maximum)")
    ext = Path(filename or "document.txt").suffix.lower()
    if ext not in files.SUPPORTED:
        raise ValueError(f"Format non pris en charge : {ext or 'inconnu'} (Word, PDF, Excel, PowerPoint, texte)")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / ("doc" + ext)
        p.write_bytes(raw)
        txt = files.extract_text(p)
    return html.unescape(txt)
