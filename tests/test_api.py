import io
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ["KAPSI_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["KAPSI_BACKEND"] = "none"

import pytest  # noqa: E402
from docx import Document  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import engine  # noqa: E402
from app.llm import llm  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)
STDS = list(engine.STANDARDS)
CLIENT = {"name": "Métal Plus SARL", "sector": "Fabrication métallique", "size": "50",
          "activities": "Découpe laser, Soudure, Peinture", "standards": ["ISO 9001", "ISO 14001"]}


def _new(**kw):
    return c.post("/api/clients", json={**CLIENT, **kw}).json()["id"]


@pytest.fixture(autouse=True)
def offline():
    llm.configure({"provider": "none"})
    yield
    llm.configure({"provider": "none"})


def test_health_and_catalog():
    assert c.get("/api/health").json()["ai"]["provider"] == "none"
    cat = c.get("/api/catalog").json()
    assert {s["code"] for s in cat["standards"]} >= {"ISO 9001", "ISO 14001", "ISO 45001", "ISO 21001", "ISO 27001"}


@pytest.mark.parametrize("std", STDS)
def test_clauses_sorted_and_specific(std):
    cl = engine.clauses(std)
    ids = [x["id"] for x in cl]
    assert ids == sorted(ids, key=engine._ckey) and len(set(ids)) == len(ids)
    for s in engine.STANDARDS[std]["specific"]:
        assert s["id"] in ids


def test_client_with_projects():
    cid = _new()
    d = c.get(f"/api/clients/{cid}").json()
    assert [p["standard"] for p in d["projects"]] == ["ISO 9001", "ISO 14001"]


@pytest.mark.parametrize("std", STDS)
def test_all_generators_every_standard_and_docx(std):
    cid = _new(standards=[std])
    for g in c.get("/api/catalog").json()["generators"]:
        r = c.post(f"/api/clients/{cid}/generate", json={"kind": g["kind"], "standard": std})
        assert r.status_code == 200, (std, g["kind"], r.text)
        doc = r.json()
        assert doc["sections"]
    docs = c.get(f"/api/clients/{cid}").json()["documents"]
    x = c.get(f"/api/documents/{docs[0]['id']}/docx")
    Document(io.BytesIO(x.content))


def test_soa_has_93_controls():
    cid = _new()
    d = c.post(f"/api/clients/{cid}/generate", json={"kind": "soa", "standard": "ISO 27001"}).json()
    assert len(d["sections"][1]["table"]["rows"]) == 93


def test_gap_flow_and_radar():
    cid = _new()
    cls = engine.clauses("ISO 14001")
    ans = {x["id"]: {"status": "C"} for x in cls}
    ans["6.1.2"] = {"status": "NC", "note": "Pas d'analyse environnementale"}
    s = c.put(f"/api/clients/{cid}/gap/ISO 14001", json={"answers": ans}).json()
    assert s["answered"] == len(cls) and s["score"] == round(100 * (len(cls) - 1) / len(cls))
    assert s["by_chapter"]["6"] < 100
    rep = c.post(f"/api/clients/{cid}/gap/ISO 14001/report").json()
    assert rep["sections"][2]["table"]["rows"][0][0] == "6.1.2"
    assert c.put(f"/api/clients/{cid}/gap/ISO 14001", json={"answers": {"4.1": {"status": "X"}}}).status_code == 400


def test_roadmap_progress():
    cid = _new()
    k = f"{engine.ROADMAP[0]['phase']}|{engine.ROADMAP[0]['tasks'][0]}"
    assert c.put(f"/api/clients/{cid}/projects/ISO 9001/progress", json={"progress": {k: True}}).status_code == 200
    d = c.post(f"/api/clients/{cid}/generate", json={"kind": "roadmap", "standard": "ISO 9001"}).json()
    assert d["sections"][1]["table"]["rows"][0][2] == "Fait"
    dash = c.get("/api/dashboard").json()
    assert any(p["roadmap"] > 0 for p in dash["projects"])


def test_third_party_audit_full_cycle():
    cid = _new(size="120")
    a = c.post(f"/api/clients/{cid}/audits", json={"type": "stage2", "standards": ["ISO 9001", "ISO 45001"], "date": "2026-12-01", "lead_auditor": "N. Selmi"}).json()
    plan = c.post(f"/api/audits/{a['id']}/plan").json()
    info = dict(plan["sections"][0]["table"]["rows"])
    assert "jour" in info["Durée indicative"] and plan["sections"][1]["table"]["rows"][-1][2].startswith("Réunion de clôture")
    f = {f"ISO 9001|{x['id']}": {"grade": "C"} for x in engine.clauses("ISO 9001")}
    f["ISO 9001|7.5"] = {"grade": "NCm", "note": "Liste des documents non à jour", "evidence": "LDV rév. 3"}
    f["ISO 45001|6.1.2"] = {"grade": "NCM", "note": "DUER absent pour l'atelier soudure"}
    f["ISO 45001|5.4"] = {"grade": "PF", "note": "Comité SST actif"}
    s = c.put(f"/api/audits/{a['id']}/findings", json={"findings": f}).json()
    assert s["counts"]["NCM"] == 1 and s["counts"]["NCm"] == 1 and s["verdict"] == "Certification non recommandée en l'état"
    s = c.put(f"/api/audits/{a['id']}/findings", json={"findings": {"ISO 45001|6.1.2": {"grade": "OA"}}}).json()
    assert s["verdict"] == "Certification recommandée sous réserve"
    rep = c.post(f"/api/audits/{a['id']}/report").json()
    ncs = next(x for x in rep["sections"] if x["heading"] == "Fiches de non-conformité")["table"]["rows"]
    assert len(ncs) == 1 and ncs[0][2] == "ISO 9001"
    assert c.put(f"/api/audits/{a['id']}/findings", json={"findings": {"ISO 9001|4.1": {"grade": "ZZ"}}}).status_code == 400


def test_audit_duration_scales():
    small = engine.audit_duration(10, ["ISO 9001"], "stage2")["days"]
    big = engine.audit_duration(500, ["ISO 9001"], "stage2")["days"]
    assert big > small >= 0.5


def test_writer_fallback_without_ai():
    cid = _new()
    d = c.post(f"/api/clients/{cid}/write", json={"standard": "ISO 9001", "doc_type": "Procédure", "subject": "Évaluation des fournisseurs"}).json()
    assert not d["ai"] and any("8.4" in b for s in d["sections"] for b in s.get("bullets", []))


class _FakeLLM(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = {"choices": [{"message": {"content": "<think>raisonnement</think>## Objet\nTexte IA.\n- point 1"}}]}
        data = json.dumps(body).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


def test_writer_with_openai_compatible_api():
    srv = HTTPServer(("127.0.0.1", 0), _FakeLLM)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = c.put("/api/settings/llm", json={"provider": "custom", "url": f"http://127.0.0.1:{srv.server_port}", "model": "x", "api_key": "k"}).json()
        assert r["has_key"] and "api_key" not in r
        assert c.post("/api/settings/llm/test").json()["ok"]
        cid = _new()
        d = c.post(f"/api/clients/{cid}/write", json={"standard": "ISO 27001", "doc_type": "Procédure", "subject": "Sauvegardes"}).json()
        assert d["ai"] and d["sections"][0]["heading"] == "Objet" and "think" not in json.dumps(d)
    finally:
        srv.shutdown()
        c.put("/api/settings/llm", json={"provider": "none"})


def test_ask_multi_standard():
    r = c.post("/api/ask", json={"question": "Que demande ISO 14001 6.1.2 sur les aspects ?"}).json()
    assert r["sources"][0].startswith("ISO 14001 §6.1.2")


def test_delete_client_cascade():
    cid = _new()
    c.post(f"/api/clients/{cid}/audits", json={"type": "stage1", "standards": ["ISO 9001"]})
    assert c.delete(f"/api/clients/{cid}").status_code == 200
    assert c.get(f"/api/clients/{cid}").status_code == 404


def test_pwa_assets():
    for p in ("/", "/manifest.webmanifest", "/sw.js", "/static/chart.umd.js", "/static/app.js"):
        assert c.get(p).status_code == 200, p


# ---------------------------------------------------------------- v2 : agents
import time as _time
from app import agents as _agents, files as _files, store as _store


def _client_files(tmp):
    from docx import Document as _D
    (tmp / "Qualite").mkdir()
    for name, txt in [("Politique qualité.docx", "Politique qualité signée par la direction"),
                      ("Liste des documents.docx", "Liste des documents en vigueur ; procédure de maîtrise documentaire"),
                      ("Programme audit.docx", "Programme d'audit interne et rapports d'audit")]:
        d = _D(); d.add_paragraph(txt); d.save(tmp / "Qualite" / name)
    (tmp / "Qualite" / "PV revue.txt").write_text("PV de revue de direction ; analyse de contexte SWOT", encoding="utf-8")


def test_files_roots_index_search_and_permissions(tmp_path):
    _client_files(tmp_path)
    r = c.post("/api/files/roots", json={"path": str(tmp_path), "label": "Client", "write": False})
    assert r.status_code == 200 and r.json()["roots"][0]["exists"]
    assert c.post("/api/files/roots", json={"path": str(tmp_path / "absent")}).status_code == 400
    st = c.post("/api/files/index").json()
    assert st["fichiers"] >= 4
    hits = c.get("/api/files/search", params={"q": "revue de direction"}).json()
    assert any("PV revue" in h["name"] for h in hits)
    import pytest as _pt
    with _pt.raises(PermissionError):
        _files.read_file("/etc/hostname")
    assert "Politique" in _files.read_file(str(tmp_path / "Qualite" / "Politique qualité.docx"))
    c.delete("/api/files/roots", params={"path": str(tmp_path)})


def test_output_never_overwrites(tmp_path):
    c.post("/api/files/roots", json={"path": str(tmp_path), "write": True})
    p1 = _files.write_output("Client X", "ISO 9001", "Doc.docx", b"1")
    p2 = _files.write_output("Client X", "ISO 9001", "Doc.docx", b"2")
    assert p1 != p2 and str(tmp_path) in p1 and open(p1, "rb").read() == b"1"
    c.delete("/api/files/roots", params={"path": str(tmp_path)})


def _wait(rid):
    for _ in range(200):
        r = c.get(f"/api/runs/{rid}").json()
        if r["status"] != "En cours":
            return r
        _time.sleep(0.1)
    raise AssertionError("agent trop long")


def test_mission_agent_end_to_end(tmp_path):
    _client_files(tmp_path)
    c.post("/api/files/roots", json={"path": str(tmp_path), "write": False})
    cid = _new(standards=["ISO 9001"])
    # une réponse humaine ne doit jamais être remplacée
    c.put(f"/api/clients/{cid}/gap/ISO 9001", json={"answers": {"4.1": {"status": "C", "note": "Vu en entretien"}}})
    rid = c.post(f"/api/clients/{cid}/agents/mission", json={"standard": "ISO 9001"}).json()["run_id"]
    r = _wait(rid)
    assert r["status"] == "Terminé", r["log"][-3:]
    assert len(r["outputs"]["documents"]) >= 20 and r["outputs"]["readiness"]["score"] >= 0
    gap = c.get(f"/api/clients/{cid}/gap/ISO 9001").json()["answers"]
    assert gap["4.1"]["note"] == "Vu en entretien"
    assert any(v["note"].startswith("[Agent]") for v in gap.values())
    acts = c.get(f"/api/clients/{cid}/actions").json()
    assert acts and all(a["cause"] and a["action"] for a in acts)
    trs = c.get(f"/api/clients/{cid}/trainings").json()
    assert len(trs) >= 4
    assert c.put(f"/api/trainings/{trs[0]['id']}", json={"status": "Réalisée"}).status_code == 200
    assert c.put(f"/api/actions/{acts[0]['id']}", json={"status": "Clôturée"}).json()["status"] == "Clôturée"
    assert c.put(f"/api/actions/{acts[0]['id']}", json={"status": "Bof"}).status_code == 400
    audits = [a for a in c.get(f"/api/clients/{cid}").json()["audits"] if a["type"] == "interne"]
    assert audits and audits[0]["lead_auditor"].startswith("Agent")
    d = r["outputs"]["documents"][0]
    assert c.get(f"/api/documents/{d['id']}").json()["meta"]["status"] == "À valider"
    assert c.post(f"/api/documents/{d['id']}/validate", json={"by": "N. Selmi"}).status_code == 200
    assert c.get(f"/api/documents/{d['id']}").json()["meta"]["status"] == "Validé"
    c.delete("/api/files/roots", params={"path": str(tmp_path)})


@pytest.mark.parametrize("key", ["preuves", "qualite", "pilote", "auditeur", "formateur", "capa", "certification"])
def test_each_agent_runs_without_folders(key):
    cid = _new(standards=["ISO 45001"])
    ans = {x["id"]: {"status": "P"} for x in engine.clauses("ISO 45001")}
    c.put(f"/api/clients/{cid}/gap/ISO 45001", json={"answers": ans})
    r = _wait(c.post(f"/api/clients/{cid}/agents/{key}", json={"standard": "ISO 45001"}).json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]


def test_precertification_is_labelled_simulation():
    cid = _new(standards=["ISO 9001"])
    r = _wait(c.post(f"/api/clients/{cid}/agents/certification", json={"standard": "ISO 9001"}).json()["run_id"])
    doc = c.get(f"/api/documents/{r['outputs']['documents'][-1]['id']}").json()
    assert "organisme certificateur accrédité" in doc["footer"]


def test_unknown_agent_and_roots_host_only():
    cid = _new()
    assert c.post(f"/api/clients/{cid}/agents/zzz", json={"standard": "ISO 9001"}).status_code == 400
    from fastapi.testclient import TestClient as _TC
    remote = _TC(app, client=("192.168.1.50", 5000))
    assert remote.post("/api/files/roots", json={"path": "/tmp"}).status_code == 403


def test_agent_tree_states():
    cid = _new(standards=["ISO 9001"])
    t = c.get(f"/api/clients/{cid}/tree/ISO 9001").json()
    st = {n["key"]: n["state"] for n in t["nodes"]}
    assert st["preuves"] == "disponible" and st["capa"] == "verrouille" and st["organisme"] == "verrouille"
    _wait(c.post(f"/api/clients/{cid}/agents/mission", json={"standard": "ISO 9001"}).json()["run_id"])
    t = c.get(f"/api/clients/{cid}/tree/ISO 9001").json()
    st = {n["key"]: n["state"] for n in t["nodes"]}
    assert all(st[k] in ("acquis", "maitrise") for k in ("preuves", "qualite", "auditeur", "formateur", "capa", "pilote"))
    assert st["certification"] == "disponible" and st["organisme"] == "verrouille"  # jamais « certifié » par Kapsi-Q
    assert t["acquired"] == 6 and c.get("/api/clients/99999/tree/ISO 9001").status_code == 404



# ---------------------------------------------------------------- Kapsi Campus (ISO 21001)
from app import campus as _campus


def test_campus_request_lifecycle_and_indicators():
    cid = _new(standards=["ISO 21001"])
    r = c.post(f"/api/clients/{cid}/campus/requests", json={"type": "tirage", "requester": "Ens.", "dept": "Info", "title": "TD", "qty": 30, "needed_by": "2000-01-01 08:00"}).json()
    assert r["form"] == "GSG-FR-03" and r["needed_by"] > r["created_at"]  # 48 h minimum imposés
    assert c.post(f"/api/clients/{cid}/campus/requests", json={"type": "zzz"}).status_code == 400
    assert c.put(f"/api/campus/requests/{r['id']}", json={"status": "Bof"}).status_code == 400
    c.put(f"/api/campus/requests/{r['id']}", json={"status": "Réalisée"})
    r2 = c.put(f"/api/campus/requests/{r['id']}", json={"status": "Réceptionnée", "satisfied": True}).json()
    assert r2["received_at"] and r2["satisfied"] == 1
    k = {i["code"]: i for i in c.get(f"/api/clients/{cid}/campus/indicators").json()["indicators"]}
    assert k["GSG-4"]["value"] == 100.0 and k["GSG-4"]["ok"] is True
    assert k["GSG-1"]["value"] is None and k["PED-1"]["mode"] == "Saisie"
    assert c.put(f"/api/clients/{cid}/campus/indicators/PED-1", json={"value": 80}).status_code == 200
    assert c.put(f"/api/clients/{cid}/campus/indicators/GSG-1", json={"value": 80}).status_code == 400
    c.put(f"/api/clients/{cid}/campus/indicators/PED-1", json={"target": 70})
    k = {i["code"]: i for i in c.get(f"/api/clients/{cid}/campus/indicators").json()["indicators"]}
    assert k["PED-1"]["value"] == 80 and k["PED-1"]["ok"] is True


def test_campus_tasks_assets_and_life():
    cid = _new(standards=["ISO 21001"])
    aid = c.post(f"/api/clients/{cid}/campus/assets", json={"category": "informatique", "code": "A104", "location": "Labo A 104", "label": "PC", "qty": 10}).json()["id"]
    tid = c.post(f"/api/clients/{cid}/campus/tasks", json={"plan": "maintenance_info", "label": "Préventif", "date": "2026-01-05", "asset_id": aid}).json()["id"]
    c.put(f"/api/campus/tasks/{tid}", json={"done": True})
    life = c.get(f"/api/campus/assets/{aid}").json()
    assert any(i["kind"] == "P" for i in life["interventions"])  # le préventif réalisé entre dans la fiche de vie
    c.post(f"/api/campus/assets/{aid}/interventions", json={"kind": "C", "description": "Disque", "effective": False})
    k = {i["code"]: i for i in c.get(f"/api/clients/{cid}/campus/indicators", params={"period": "2026"}).json()["indicators"]}
    assert k["GSG-7a"]["value"] == 100.0
    assert c.get(f"/api/clients/{cid}/campus/indicators", params={"period": "X9"}).status_code == 400


def test_guichet_code_ticket_and_reception():
    cid = _new(standards=["ISO 21001"])
    code = c.get(f"/api/clients/{cid}/campus/guichet").json()["code"]
    assert c.get(f"/api/guichet/{cid}", params={"code": "000000"}).status_code == 403
    r = c.post(f"/api/guichet/{cid}", json={"code": code, "type": "informatique", "requester": "X", "title": "PC en panne"}).json()
    t = c.get(f"/api/guichet/{cid}/ticket/{r['ticket']}", params={"code": code}).json()
    assert t["status"] == "Nouvelle"
    assert c.post(f"/api/guichet/{cid}/ticket/{r['ticket']}/receive", json={"code": code}).status_code == 409
    rid = _campus.find_ticket(cid, r["ticket"])["id"]
    c.put(f"/api/campus/requests/{rid}", json={"status": "Réalisée"})
    assert c.post(f"/api/guichet/{cid}/ticket/{r['ticket']}/receive", json={"code": code, "satisfied": False}).json()["status"] == "Réceptionnée"
    rc = c.post(f"/api/guichet/{cid}", json={"code": code, "kind": "reclamation", "subject": "Le Wi-Fi ne marche pas au labo"}).json()
    assert rc["service"] == "Informatique"
    from fastapi.testclient import TestClient as _TC
    assert _TC(app, client=("192.168.1.9", 5000)).get(f"/api/clients/{cid}/campus/guichet", params={"renew": True}).status_code == 403


def test_campus_demo_and_all_agents():
    cid = _new(standards=["ISO 21001"])
    s = c.post(f"/api/clients/{cid}/campus/demo").json()
    assert s["assets"] > 100 and s["kpi_ok"] + s["kpi_ko"] >= 8
    assert c.post(f"/api/clients/{cid}/campus/demo").status_code == 409
    r = _wait(c.post(f"/api/clients/{cid}/agents/campus_pilote", json={"standard": "ISO 21001"}).json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]
    assert len(r["outputs"]["documents"]) >= 10
    assert any(a["source"].startswith("Indicateur") for a in c.get(f"/api/clients/{cid}/actions").json())
    keys = [a["key"] for a in c.get("/api/agents", params={"campus_only": True}).json()]
    assert "campus_tableau" in keys and "mission" not in [a["key"] for a in c.get("/api/agents").json() if a["key"].startswith("campus_")]



# ---------------------------------------------------------------- SMOE : tous les processus
from app import smoe as _smoe


def test_smoe_registers_status_and_indicators():
    cid = _new(standards=["ISO 21001"])
    meta = c.get("/api/smoe/meta").json()
    assert set(meta) == {"DIR", "PAC", "PED-04", "GSP-05", "EXD-06", "GSA-07", "GRH-08", "GVU-10", "GAF-11"}
    r = c.post(f"/api/clients/{cid}/smoe/PED-04/seances", json={"data": {"module": "Réseaux", "programmees": 28, "realisees": 27}}).json()
    assert r["status"] == "En cours" and r["data"]["realisees"] == 27
    assert c.post(f"/api/clients/{cid}/smoe/PED-04/seances", json={"data": {"programmees": "abc"}}).status_code == 400
    assert c.post(f"/api/clients/{cid}/smoe/PED-04/zzz", json={"data": {}}).status_code == 400
    assert c.put(f"/api/smoe/records/{r['id']}", json={"status": "Bof"}).status_code == 400
    k = {i["code"]: i for i in c.get(f"/api/clients/{cid}/campus/indicators").json()["indicators"]}
    assert k["PED-1"]["value"] == 96.4 and k["PED-1"]["mode"] == "Automatique" and k["PED-1"]["ok"] is True
    d = c.post(f"/api/clients/{cid}/smoe/GSA-07/documents", json={"data": {"document": "Relevé de notes"}}).json()
    assert d["due"] and c.put(f"/api/smoe/records/{d['id']}", json={"status": "Remise"}).json()["done_at"]
    k = {i["code"]: i for i in c.get(f"/api/clients/{cid}/campus/indicators").json()["indicators"]}
    assert k["GSA-2"]["value"] == 100.0 and k["GSA-1"]["lower_better"] is True
    assert c.post(f"/api/clients/{cid}/smoe/GSA-07/documents", json={"data": {"document": "Carte grise"}}).status_code == 400


def test_smoe_guichet_types_and_ticket():
    cid = _new(standards=["ISO 21001"])
    code = c.get(f"/api/clients/{cid}/campus/guichet").json()["code"]
    types = c.get(f"/api/guichet/{cid}", params={"code": code}).json()["types"]
    assert "smoe:GSA-07:documents" in types and types["smoe:GSA-07:documents"]["fields"]
    r = c.post(f"/api/guichet/{cid}", json={"code": code, "type": "smoe:GSA-07:documents", "requester": "Étudiant X", "details": {"document": "Attestation d'inscription", "niveau": "L2"}}).json()
    assert r["ticket"].startswith("S-") and r["service"] == "Scolarité"
    t = c.get(f"/api/guichet/{cid}/ticket/{r['ticket']}", params={"code": code}).json()
    assert t["status"] == "Demandée" and "Remise" in t["statuses"]
    rec = _smoe.find_ticket(cid, r["ticket"])
    assert rec["data"]["etudiant"] == "Étudiant X"
    assert c.post(f"/api/guichet/{cid}", json={"code": code, "type": "smoe:XXX:yy"}).status_code == 400


def test_smoe_demo_and_pilote():
    cid = _new(standards=["ISO 21001"])
    assert c.post(f"/api/clients/{cid}/smoe/demo").json()["ok"]
    assert c.post(f"/api/clients/{cid}/smoe/demo").status_code == 409
    ov = c.get(f"/api/clients/{cid}/smoe").json()
    assert len(ov) == 9 and all(sum(r["n"] for r in o["registers"]) > 0 for o in ov)
    k = c.get(f"/api/clients/{cid}/campus/indicators").json()["indicators"]
    auto = [i for i in k if i["process"] not in ("GSG",) and i["mode"] == "Automatique" and i["value"] is not None]
    assert len(auto) >= 25
    r = _wait(c.post(f"/api/clients/{cid}/agents/campus_smoe", json={"standard": "ISO 21001"}).json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]
    titles = [d["title"] for d in r["outputs"]["documents"]]
    assert sum(t.startswith("Fiche processus") for t in titles) == 9 and any("revue de direction" in t for t in titles)
    keys = [a["key"] for a in c.get("/api/agents", params={"campus_only": True}).json()]
    assert "campus_smoe" in keys and "smoe_fiches" in keys



# ---------------------------------------------------------------- Pilotes IA
from app import pilots as _pilots
import datetime as _dt


def test_ai_pilots_run_alerts_and_mandate():
    cid = _new(standards=["ISO 21001"])
    c.post(f"/api/clients/{cid}/smoe/demo"); c.post(f"/api/clients/{cid}/campus/demo")
    st = c.get(f"/api/clients/{cid}/pilots").json()
    assert len(st["pilots"]) == 10 and st["auto"] == "off" and all(p["human"] for p in st["pilots"])
    # un statut saisi par une personne n'est jamais modifié par les pilotes IA
    before = {(r["id"], r["status"]) for r in _smoe.records(cid, "GSA-07", "documents", 5000)}
    r = _wait(c.post(f"/api/clients/{cid}/agents/pia_tous", json={"standard": "ISO 21001"}).json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]
    assert {(x["id"], x["status"]) for x in _smoe.records(cid, "GSA-07", "documents", 5000)} == before
    assert sum(d["title"].startswith("Point du Pilote IA") for d in r["outputs"]["documents"]) == 10
    st = c.get(f"/api/clients/{cid}/pilots").json()
    assert all(p["health"] is not None for p in st["pilots"]) and any(p["alerts"] for p in st["pilots"])
    acts = c.get(f"/api/clients/{cid}/actions").json()
    assert any(a["source"].startswith("Pilote IA") for a in acts) and all(a["status"] == "Ouverte" for a in acts if a["source"].startswith("Pilote IA"))
    # un second passage n'ouvre pas de doublon
    n = len(acts); _wait(c.post(f"/api/clients/{cid}/agents/pia_tous", json={"standard": "ISO 21001"}).json()["run_id"])
    assert len(c.get(f"/api/clients/{cid}/actions").json()) == n


def test_ai_pilot_settings_and_schedule():
    cid = _new(standards=["ISO 21001"])
    st = c.put(f"/api/clients/{cid}/pilots", json={"auto": "hebdomadaire", "humans": {"GSA-07": "Mme Scolarité"}}).json()
    assert st["auto"] == "hebdomadaire" and next(p for p in st["pilots"] if p["code"] == "GSA-07")["human"] == "Mme Scolarité"
    assert c.put(f"/api/clients/{cid}/pilots", json={"auto": "toujours"}).status_code == 400
    assert c.put(f"/api/clients/{cid}/pilots", json={"humans": {"ZZZ": "x"}}).status_code == 400
    monday = _dt.datetime(2026, 11, 30, 8, 0); tuesday = monday + _dt.timedelta(days=1)
    assert _pilots._due(cid, "hebdomadaire", monday) and not _pilots._due(cid, "hebdomadaire", tuesday)
    assert _pilots._due(cid, "quotidien", tuesday) and not _pilots._due(cid, "off", monday)
    assert not _pilots._due(cid, "quotidien", tuesday.replace(hour=6))



def test_iso21001_2025_and_transition_plan():
    from app import engine as _e
    assert _e.STANDARDS["ISO 21001"]["version"] == "2025"
    ids = [x["id"] for x in _e.clauses("ISO 21001")]
    assert {"5.1.3", "8.5.5", "8.7", "6.3"} <= set(ids)
    cid = _new(standards=["ISO 21001"])
    r = c.post(f"/api/clients/{cid}/generate", json={"kind": "transition_21001", "standard": "ISO 21001"})
    assert r.status_code == 200 and "2018 → 2025" in r.json()["title"]


# ---------------------------------------------------------------- Kapsi Ops (52 agents)
from app import ops as _ops
from app import store


def test_ops_fleet_has_52_agents_in_5_teams():
    cat = c.get("/api/ops/agents").json()
    assert len(cat) == 52 and len({a["key"] for a in cat}) == 52
    teams = {}
    for a in cat:
        teams[a["team"]] = teams.get(a["team"], 0) + 1
    assert teams == {"mise_en_place": 8, "experts": 8, "campus": 11, "pilotes": 11, "ops": 14}
    assert all(a["scope"] == "cabinet" for a in cat if a["team"] == "ops")
    o = c.get("/api/ops").json()
    assert o["agents"] == 52 and sum(t["count"] for t in o["teams"]) == 52 and len(o["per_day"]) == 14
    # les agents du cabinet ne s'affichent pas dans les agents d'un client
    assert not any(a["key"].startswith("ops_") for a in c.get("/api/agents").json())


def test_ops_superviseur_reads_whole_cabinet_without_changing_anything():
    cid = _new(standards=["ISO 9001"])
    c.post(f"/api/clients/{cid}/actions", json={"standard": "ISO 9001", "clause": "8.4", "action": "Évaluer les fournisseurs", "owner": "M. Achats", "due": "2020-01-01"})
    before = [(a["id"], a["status"]) for a in store.list_actions()]
    n_clients = len(c.get("/api/clients").json())
    r = _wait(c.post("/api/ops/agents/ops_superviseur").json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]
    assert r["client"] == _ops.cabinet_name() and r["standard"] == "Multi-normes"
    assert len(r["outputs"]["documents"]) == 13 and r["outputs"]["relances"]["actions"] >= 1
    assert [(a["id"], a["status"]) for a in store.list_actions()] == before
    assert len(c.get("/api/clients").json()) == n_clients  # aucun client « Cabinet » créé
    doc = c.get(f"/api/documents/{r['outputs']['documents'][0]['id']}").json()
    assert doc["meta"]["status"] == "À valider" and doc["kind"] == "ops"
    assert c.get(f"/api/documents/{r['outputs']['documents'][-1]['id']}/docx").status_code == 200
    al = c.get("/api/ops/alerts").json()
    assert any(a["domain"] == "Actions" and a["who"] == "M. Achats" for a in al)
    assert any(x["agent_name"] == "Superviseur Ops" and x["client"] == _ops.cabinet_name() for x in c.get("/api/runs").json())


def test_ops_scope_is_enforced():
    cid = _new()
    assert c.post(f"/api/clients/{cid}/agents/ops_rapport", json={"standard": "ISO 9001"}).status_code == 400
    assert c.post("/api/ops/agents/mission").status_code == 400
    assert c.post("/api/ops/agents/zzz").status_code == 400


def test_expert_uses_its_own_standard_and_opens_actions_once():
    cid = _new(standards=["ISO 27001"])
    c.put(f"/api/clients/{cid}/gap/ISO 27001", json={"answers": {"6.1.3": {"status": "NC"}, "A.8": {"status": "C"}}})
    r = _wait(c.post(f"/api/clients/{cid}/agents/expert_27001", json={"standard": "ISO 9001"}).json()["run_id"])
    assert r["status"] == "Terminé", r["log"][-3:]
    assert r["standard"] == "ISO 27001" and r["outputs"]["documents"][0]["title"].startswith("Note d'expertise ISO 27001")
    acts = [a for a in c.get(f"/api/clients/{cid}/actions").json() if a["source"] == "Expert ISO 27001"]
    assert [a["clause"] for a in acts] == ["6.1.3"] and acts[0]["status"] == "Ouverte"
    _wait(c.post(f"/api/clients/{cid}/agents/expert_27001", json={"standard": "ISO 27001"}).json()["run_id"])
    assert len([a for a in c.get(f"/api/clients/{cid}/actions").json() if a["source"] == "Expert ISO 27001"]) == 1
    assert {p["standard"] for p in c.get(f"/api/clients/{cid}").json()["projects"]} == {"ISO 27001"}


def test_certification_cycles():
    cid = _new(standards=["ISO 14001"])
    d0 = (_dt.date.today() - _dt.timedelta(days=330)).isoformat()
    c.post(f"/api/clients/{cid}/audits", json={"type": "stage2", "standards": ["ISO 14001"], "date": d0})
    x = next(x for x in _ops.cycles() if x["client_id"] == cid)
    assert x["step"] == "Surveillance 1" and x["level"] == "alerte" and 0 < x["days"] <= 90
    assert any(a["domain"] == "Certification" for a in _ops.alerts())
    c.post(f"/api/clients/{cid}/audits", json={"type": "surveillance", "standards": ["ISO 14001"], "date": _dt.date.today().isoformat()})
    x = next(x for x in _ops.cycles() if x["client_id"] == cid)
    assert x["step"] == "Surveillance 2" and x["level"] == "info"


def test_ops_settings_and_schedule():
    o = c.put("/api/ops/settings", json={"auto": "quotidien", "capacity": 20, "cabinet": "Cabinet Selmi Conseil"}).json()
    assert o["auto"] == "quotidien" and o["capacity"] == 20 and o["cabinet"] == "Cabinet Selmi Conseil"
    assert c.put("/api/ops/settings", json={"auto": "toujours"}).status_code == 400
    assert c.put("/api/ops/settings", json={"capacity": 0}).status_code == 400
    assert c.put("/api/ops/settings", json={"cabinet": "  "}).status_code == 400
    monday = _dt.datetime(2026, 11, 30, 8, 0)
    store.set_setting("ops.autolast", "")
    assert _ops._due("quotidien", monday) and not _ops._due("off", monday) and not _ops._due("quotidien", monday.replace(hour=6))
    assert _ops._due("hebdomadaire", monday) and not _ops._due("hebdomadaire", monday + _dt.timedelta(days=1))
    c.put("/api/ops/settings", json={"auto": "off", "cabinet": "Cabinet"})

# ------------------------------------------------------- revue documentaire (2.6)
PROC_FR = """PROCÉDURE ACHATS ET ÉVALUATION DES FOURNISSEURS
Référence : PR-ACH-01   Version : 3   Date d'application : 01/10/2026
Rédigé par : Responsable achats   Vérifié par : RQ   Approuvé par : Directeur général
1. Objet. Cette procédure définit la sélection, l'évaluation et la réévaluation des fournisseurs.
2. Domaine d'application. Elle s'applique à tous les achats et à la sous-traitance.
3. Responsabilités. Le responsable achats tient la liste des fournisseurs agréés.
4. Déroulement. Toute livraison non conforme est isolée et fait l'objet d'une réclamation.
5. Enregistrements. Fiche d'évaluation fournisseur, archivée 3 ans."""

PROC_AR = """إجراء معالجة الشكاوى والإجراءات التصحيحية
المرجع: PR-QUA-05 الإصدار: 2
إعداد: مسؤول الجودة. اعتماد: المدير العام.
الغرض: يحدد هذا الإجراء طريقة استقبال شكاوى العملاء ومعالجتها.
مجال التطبيق: ينطبق على جميع الشكاوى.
سير العمل: تسجل الشكوى، ثم يتم تحليل السبب الجذري واتخاذ الإجراء التصحيحي والتحقق من فعالية الإجراء.
السجلات: سجل الشكاوى، مدة الحفظ 3 سنوات."""


def test_review_procedure_french_cites_passages_and_flags_2026():
    from app import docreview
    a = docreview.analyse(PROC_FR, "ISO 9001")
    assert a["scope"] == "procedure" and a["lang"] == "fr"
    by = {r["id"]: r for r in a["clauses"]}
    assert by["8.4"]["status"] == "covered"
    assert any("fournisseurs agréés" in p for p in by["8.4"]["passages"])  # citation exacte, texte d'origine
    assert by["4.3"]["status"] == "missing"  # « domaine d'application » de la procédure n'est pas le périmètre du SMQ
    assert {s["key"] for s in a["structure"] if not s["present"]} >= {"refs", "defs"}
    assert not next(x for x in a["transition"] if x["clause"] == "5.1")["present"]


def test_review_arabic_document_and_rtl_report():
    from app import docreview
    a = docreview.analyse(PROC_AR, "ISO 9001")
    assert a["lang"] == "ar"
    assert next(r for r in a["clauses"] if r["id"] == "10.2")["status"] == "covered"
    cid = _new(standards=["ISO 9001"])
    r = c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 9001", "text": PROC_AR, "lang": "ar", "filename": "PR-QUA-05.txt"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["dir"] == "rtl" and d["kind"] == "doc_review" and "المراجعة الوثائقية" in d["title"]
    w = c.get(f"/api/documents/{d['id']}/docx")
    assert w.status_code == 200
    body = Document(io.BytesIO(w.content)).element.body.xml
    assert "w:bidi" in body and "w:bidiVisual" in body


def test_review_upload_docx_and_open_actions_without_duplicates():
    import base64
    buf = io.BytesIO(); dd = Document()
    for line in PROC_FR.splitlines():
        dd.add_paragraph(line)
    dd.save(buf)
    cid = _new(standards=["ISO 9001"])
    payload = {"standard": "ISO 9001", "filename": "PR-ACH-01.docx", "content_b64": base64.b64encode(buf.getvalue()).decode(),
               "create_actions": True}
    r1 = c.post(f"/api/clients/{cid}/review", json=payload).json()
    assert r1["summary"]["scope"] == "procedure" and r1["actions_opened"] >= 1
    assert any(a["source"] == "Revue documentaire" for a in c.get(f"/api/clients/{cid}/actions").json())
    r2 = c.post(f"/api/clients/{cid}/review", json=payload).json()
    assert r2["actions_opened"] == 0  # pas de doublon tant que l'action est ouverte


def test_review_system_scope_and_other_standard():
    manual = "\n".join(f"{r['id']} {r['title']}. " + " ".join(r.get("evidence", [])) + "." for r in engine.clauses("ISO 14001"))
    cid = _new(standards=["ISO 14001"])
    d = c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 14001", "text": manual, "scope": "system"}).json()
    assert d["summary"]["scope"] == "system" and d["summary"]["score"] >= 50


def test_review_rejects_bad_input():
    cid = _new()
    assert c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 9001", "text": "trop court"}).status_code == 400
    assert c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 9001", "text": PROC_FR, "lang": "de"}).status_code == 400
    assert c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 9001", "filename": "x.exe", "content_b64": "AAAA"}).status_code == 400
    assert c.post(f"/api/clients/{cid}/review", json={"standard": "ISO 9001", "path": "/etc/passwd"}).status_code == 403
