"""Tests de kapsi-ops : structure des 52 agents et des commandes, scripts de données, factures et KPI."""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / ".claude" / "agents"
SKILLS = ROOT / ".claude" / "skills"
TOOLS = {"Read", "Write", "Edit", "Glob", "Grep", "Bash", "WebSearch", "WebFetch", "Agent", "Skill"}
EXECS = {"ceo", "cmo", "cro", "coo", "cfo"}


def front(p: Path) -> tuple[dict, str]:
    t = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", t, re.S)
    assert m, f"{p} : frontmatter absent"
    return yaml.safe_load(m.group(1)), m.group(2)


def all_agents() -> dict[str, tuple[dict, str, Path]]:
    out = {}
    for p in sorted(AGENTS.rglob("*.md")):
        fm, body = front(p)
        assert fm["name"] not in out, f"nom en double : {fm['name']}"
        out[fm["name"]] = (fm, body, p)
    return out


def test_52_agents_valid_frontmatter():
    ags = all_agents()
    assert len(ags) == 52
    assert EXECS <= set(ags)
    per_dir = {}
    for name, (fm, body, p) in ags.items():
        per_dir[p.parent.name] = per_dir.get(p.parent.name, 0) + 1
        assert re.fullmatch(r"[a-z0-9-]+", name) and p.stem == name
        assert 30 <= len(fm["description"]) <= 300, name
        assert fm["model"] in {"opus", "sonnet", "haiku", "fable", "inherit"}
        tools = {t.strip() for t in fm["tools"].split(",")}
        assert tools <= TOOLS, (name, tools - TOOLS)
        assert ("Agent" in tools) == (name in EXECS), f"{name} : seuls les dirigeants délèguent"
        assert len(body) > 400
    assert per_dir == {"0-direction": 5, "1-cmo": 13, "2-cro": 12, "3-coo": 11, "3-cfo": 11}


def test_every_agent_reference_exists():
    ags = all_agents()
    texts = [b for _, b, _ in ags.values()]
    texts += [p.read_text(encoding="utf-8") for p in SKILLS.rglob("SKILL.md")]
    texts += [p.read_text(encoding="utf-8") for p in (ROOT / "context").glob("*.md")]
    known_non_agents = {"brouillon", "emise", "payee", "partielle", "idee", "prospect", "partenaire", "decouverte",
                        "en_cours", "ouvert", "refusé — à revoir"}
    refs = set()
    for t in texts:
        refs |= {r for r in re.findall(r"`([a-z]+(?:-[a-z]+)+|ceo|cmo|cro|coo|cfo)`", t)}
    missing = sorted(r for r in refs if r not in ags and r not in known_non_agents)
    assert not missing, f"agents cités mais inexistants : {missing}"


def test_each_specialist_belongs_to_its_executive_team():
    ags = all_agents()
    for exe, folders in {"cmo": ["1-cmo"], "cro": ["2-cro"], "coo": ["3-coo"], "cfo": ["3-cfo"]}.items():
        body = ags[exe][1]
        for name, (_, _, p) in ags.items():
            if p.parent.name in folders:
                assert f"`{name}`" in body, f"{name} absent de l'équipe du {exe}"


def test_skills_valid():
    names = set()
    for p in SKILLS.rglob("SKILL.md"):
        fm, body = front(p)
        assert fm["name"] == p.parent.name and len(fm["description"]) <= 1536
        names.add(fm["name"])
    assert names == {"ceo-brief", "campagne", "prospecter", "facture", "support", "chiffres", "valider"}
    for side_effect in ("facture", "valider"):
        assert front(SKILLS / side_effect / "SKILL.md")[0].get("disable-model-invocation") is True


def test_settings_start_as_ceo_and_block_network():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["agent"] == "ceo"
    assert {"Bash(curl *)", "Bash(git push *)"} <= set(s["permissions"]["deny"])


# --------------------------------------------------------------- scripts
@pytest.fixture()
def sandbox(tmp_path):
    for d in ("config", "data", "scripts"):
        shutil.copytree(ROOT / d, tmp_path / d)
    (tmp_path / "outbox" / "finance").mkdir(parents=True)
    (tmp_path / "reports").mkdir()
    return tmp_path


def run(root: Path, script: str, *args) -> subprocess.CompletedProcess:
    env = {**os.environ, "KAPSI_OPS_ROOT": str(root)}
    return subprocess.run([sys.executable, str(root / "scripts" / script), *args], capture_output=True, text=True, env=env)


def rows(root: Path, rel: str) -> list[dict]:
    with (root / rel).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def add(root: Path, rel: str, *data: list):
    with (root / rel).open("a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(data)


def test_repository_data_is_valid():
    r = run(ROOT, "check_data.py")
    assert r.returncode == 0, r.stdout


def test_check_data_catches_errors(sandbox):
    add(sandbox, "data/crm/opportunites.csv", ["O002", "C999", "Kapsi-Q", "abc", "TND", "gagne", "50", "2027-13-01", "", "", "", ""])
    r = run(sandbox, "check_data.py")
    assert r.returncode == 1
    for frag in ("C999", "« abc »", "« gagne »", "2027-13-01"):
        assert frag in r.stdout


def test_invoice_tunisia_numbering_and_totals(sandbox):
    r = run(sandbox, "invoice.py", "--compte", "C001", "--ligne", "Licence annuelle Kapsi-Q on-premise|1|6000",
            "--ligne", "Formation|2|400", "--date", "2026-12-05")
    assert r.returncode == 0, r.stderr
    f = rows(sandbox, "data/finance/factures.csv")[-1]
    assert f["numero"] == "SC-2026-0001" and f["client"] == "BIMCOT" and f["statut"] == "brouillon"
    assert float(f["montant_ht"]) == 6800 and float(f["taux_tva"]) == 19 and float(f["montant_ttc"]) == 8092
    assert f["date_echeance"] == "2027-01-04"
    html = (sandbox / "outbox" / "finance" / "SC-2026-0001.html").read_text(encoding="utf-8")
    assert "BROUILLON" in html and "<mark>À compléter</mark>" in html and "8 092.000 TND" in html
    assert "SWIFT/BIC" in r.stdout  # avertissement : coordonnées bancaires à compléter
    r2 = run(sandbox, "invoice.py", "--compte", "C001", "--ligne", "Support|1|100", "--date", "2026-12-06")
    assert rows(sandbox, "data/finance/factures.csv")[-1]["numero"] == "SC-2026-0002"
    assert run(sandbox, "check_data.py").returncode == 0


def test_invoice_saudi_export_withholding_english(sandbox):
    r = run(sandbox, "invoice.py", "--client", "Gulf Quality Co.", "--pays", "Arabie saoudite", "--devise", "USD",
            "--langue", "en", "--ligne", "Kapsi-Q on-premise licence (1 year)|1|5000", "--retenue", "15", "--dry-run")
    s = json.loads(r.stdout)
    assert s["taux_tva"] == 0 and s["ttc"] == 5000 and s["retenue"] == 750 and s["net"] == 4250
    assert any("export" in m for m in s["mentions"]) and any("gross-up" in m for m in s["mentions"])
    assert len(rows(sandbox, "data/finance/factures.csv")) == 0  # --dry-run n'écrit rien


def test_invoice_rejects_bad_input(sandbox):
    assert run(sandbox, "invoice.py", "--client", "X", "--ligne", "sans prix").returncode == 2
    assert run(sandbox, "invoice.py", "--compte", "C404", "--ligne", "a|1|1").returncode == 2


def test_kpi_figures(sandbox):
    add(sandbox, "data/crm/comptes.csv", ["C002", "Gulf Quality Co.", "Arabie saoudite", "Conseil", "client", "", "", "2026-10-01", ""])
    add(sandbox, "data/finance/abonnements.csv", ["A1", "C002", "Kapsi-Q Pro", "149", "USD", "2026-10-01", "", "actif"],
        ["A2", "C001", "Kapsi-Q Starter", "150", "TND", "2026-09-01", "2026-11-30", "resilie"])
    add(sandbox, "data/finance/factures.csv",
        ["SC-2026-0001", "2026-10-01", "C002", "Gulf Quality Co.", "Arabie saoudite", "USD", "1000", "0", "0", "1000", "0", "emise", "2026-10-31", "", ""],
        ["SC-2026-0002", "2026-12-02", "C001", "BIMCOT", "Tunisie", "TND", "1000", "19", "190", "1190", "0", "partielle", "2027-01-01", "", ""])
    add(sandbox, "data/finance/paiements.csv", ["2026-12-03", "VIR1", "SC-2026-0002", "500", "TND", "virement", "5", ""])
    add(sandbox, "data/finance/taux_change.csv", ["2026-12-01", "USD", "3.1"])
    add(sandbox, "data/support/tickets.csv", ["T1", "2026-12-01", "C002", "email", "en", "installation", "P2", "ouvert", "Docker", "", ""])
    add(sandbox, "data/finance/depenses.csv", ["2026-12-02", "GPU cloud", "Fournisseur", "Entraînement", "40", "USD", "facture.pdf"])
    k = json.loads(run(sandbox, "kpi.py", "--json", "--date", "2026-12-05").stdout)
    assert k["revenus"]["mrr"] == {"USD": 149.0} and k["revenus"]["mrr_tnd"] == pytest.approx(461.9)
    assert k["revenus"]["facture_mois_ht"] == {"TND": 1000.0} and k["revenus"]["encaisse_mois"] == {"TND": 500.0}
    assert k["creances"]["par_anciennete"]["31_60"] == {"USD": 1000.0}
    assert k["creances"]["par_anciennete"]["non_echu"] == {"TND": 690.0}
    assert k["pipeline"]["ouvertes"] == 1 and k["pipeline"]["sans_montant"] == ["O001"]
    assert [t["id"] for t in k["support"]["hors_delai"]] == ["T1"]
    assert k["depenses"]["total_mois"] == {"USD": 40.0}
    assert any("SWIFT" in a or "swift_bic" in a for a in k["alertes"]) and any("T1" in a for a in k["alertes"])
    r = run(sandbox, "kpi.py", "--date", "2026-12-05")
    assert r.returncode == 0 and (sandbox / "reports" / "kpi-2026-12-05.md").exists()
