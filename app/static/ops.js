/* Kapsi Ops : centre des opérations des 52 agents (flotte, équipes, alertes, exécutions, réglages). */
const TEAM_COLOR = { mise_en_place: "#7b2ff7", experts: "#2a6fb0", campus: "#1e7a4c", pilotes: "#b86e00", ops: "#c92a45" };
const teamPill = (t, n) => `<span class="pill" style="background:${TEAM_COLOR[t] || "#555"}">${esc(n)}</span>`;

ROUTES.ops = async (tab = "vue") => {
  title("Kapsi Ops");
  const tabs = [["vue", "Vue d'ensemble"], ["agents", "Les 52 agents"], ["alertes", "Alertes"], ["executions", "Exécutions"], ["reglages", "Réglages"]];
  view.innerHTML = `<div class="tabs">${tabs.map(([k, l]) => `<button data-t="${k}" class="${k === tab ? "on" : ""}">${l}</button>`).join("")}</div><div id="otab"></div>`;
  $$(".tabs button").forEach((b) => (b.onclick = () => { stack[stack.length - 1][1] = [b.dataset.t]; render(); }));
  await OTABS[tab]($("#otab"));
};

const OTABS = {};
const launchOps = async (key) => { const r = await send(`/api/ops/agents/${key}`); nav("run", r.run_id); };

OTABS.vue = async (el) => {
  const o = await get("/api/ops");
  el.innerHTML = `<div class="kpis">
      <div class="kpi"><b>${o.agents}</b><small>Agents en service</small></div>
      <div class="kpi"><b>${o.runs_30d}</b><small>Exécutions (30 jours)</small></div>
      <div class="kpi"><b>${pct(o.success)}</b><small>Taux de réussite</small></div>
      <div class="kpi"><b>${o.running}</b><small>En cours</small></div>
      <div class="kpi"><b>${o.alerts_high}</b><small>Alertes prioritaires (${o.alerts} au total)</small></div>
      <div class="kpi"><b>${o.to_validate}</b><small>Documents à valider</small></div>
    </div>
    <section class="card"><div class="row"><div class="grow"><h2 style="margin:0">Tournée Ops · ${esc(o.cabinet)}</h2><div class="sub">Le Superviseur Ops fait passer les 13 agents d'opérations sur tout le cabinet : ${o.clients} client(s), ${o.projects} projet(s). Passage automatique : <b>${{ off: "désactivé", quotidien: "chaque jour à 7 h", hebdomadaire: "chaque lundi à 7 h" }[o.auto]}</b>.</div></div>
      <button class="btn" id="osup">▶ Lancer le Superviseur Ops</button></div></section>
    <div class="cols"><section class="card"><h2>Exécutions sur 14 jours</h2><div style="height:220px"><canvas id="oday" aria-label="Exécutions d'agents par jour"></canvas></div></section>
    <section class="card"><h2>Équipes</h2><ul class="list">${o.teams.map((t) => `<li><div>${teamPill(t.key, t.name)} <b>${t.count} agents</b><div class="sub">${esc(t.desc)}</div></div><span class="sub">${t.runs} exéc.</span></li>`).join("")}</ul></section></div>
    <section class="card"><h2>Mandat des agents Ops</h2><div class="cols"><div><b>Peuvent</b><ul class="sub">${o.rights.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div><div><b>Ne peuvent pas</b><ul class="sub">${o.forbidden.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div></div></section>`;
  chart($("#oday"), { type: "bar", data: { labels: Object.keys(o.per_day).map((d) => d.slice(5)), datasets: [{ label: "Exécutions", data: Object.values(o.per_day), backgroundColor: "#9b2cf0", borderRadius: 6 }] },
    options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } } });
  $("#osup").onclick = () => launchOps("ops_superviseur");
};

OTABS.agents = async (el) => {
  const [cat, cl] = await Promise.all([get("/api/ops/agents"), get("/api/clients")]);
  const teams = [...new Map(cat.map((a) => [a.team, a.team_name])).entries()];
  el.innerHTML = `<section class="card"><div class="row"><input id="oq" class="grow" placeholder="Rechercher un agent (nom, mission)…" aria-label="Rechercher un agent">
      <select id="oteam" style="max-width:220px" aria-label="Équipe"><option value="">Toutes les équipes (${cat.length})</option>${teams.map(([k, n]) => `<option value="${k}">${esc(n)} (${cat.filter((a) => a.team === k).length})</option>`).join("")}</select></div>
      <div class="row" style="margin-top:.6rem"><label for="ocl" class="sub" style="margin:0">Client des agents « client »</label><select id="ocl" class="grow" style="max-width:360px">${cl.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("")}</select>
      <label for="ostd" class="sub" style="margin:0">Norme</label><select id="ostd" style="max-width:160px">${CAT.standards.map((s) => `<option>${esc(s.code)}</option>`).join("")}</select></div></section>
    <div id="olist"></div>`;
  const draw = () => {
    const q = $("#oq").value.toLowerCase(), t = $("#oteam").value;
    const list = cat.filter((a) => (!t || a.team === t) && (!q || (a.name + " " + a.desc).toLowerCase().includes(q)));
    $("#olist").innerHTML = teams.filter(([k]) => list.some((a) => a.team === k)).map(([k, n]) => `<section class="card"><h2>${teamPill(k, n)} ${list.filter((a) => a.team === k).length} agent(s)</h2>
      <div class="grid">${list.filter((a) => a.team === k).map((a) => `<div class="tile agent ${a.key === "ops_superviseur" ? "lead" : ""}"><b>${esc(a.name)}</b><small>${esc(a.desc)}</small>
        <small>${a.scope === "cabinet" ? "Tout le cabinet" : "Par client"}${a.standard ? " · " + esc(a.standard) : ""} · ${a.runs} exéc. (30 j)${a.rate !== null ? " · " + a.rate + " % réussite" : ""}${a.fail ? ` · <b style="color:#c92a45">${a.fail} échec(s)</b>` : ""}</small>
        <button class="btn sm" data-k="${a.key}" data-scope="${a.scope}" style="margin-top:.6rem">Lancer</button></div>`).join("")}</div></section>`).join("") || `<div class="card empty">Aucun agent ne correspond.</div>`;
    $$("#olist [data-k]").forEach((b) => (b.onclick = async () => {
      if (b.dataset.scope === "cabinet") return launchOps(b.dataset.k);
      if (!cl.length) return toast("Créez d'abord un client");
      const a = cat.find((x) => x.key === b.dataset.k);
      const r = await send(`/api/clients/${$("#ocl").value}/agents/${a.key}`, { standard: a.standard || $("#ostd").value });
      nav("run", r.run_id);
    }));
  };
  $("#oq").oninput = draw; $("#oteam").onchange = draw; draw();
};

OTABS.alertes = async (el) => {
  const al = await get("/api/ops/alerts");
  const doms = [...new Set(al.map((a) => a.domain))];
  el.innerHTML = `<section class="card"><div class="row"><h2 class="grow" style="margin:0">Alertes du cabinet (${al.length})</h2>
      <select id="odom" style="max-width:240px" aria-label="Domaine"><option value="">Tous les domaines</option>${doms.map((d) => `<option>${esc(d)}</option>`).join("")}</select>
      <button class="btn alt" id="oal">Produire le document d'alertes</button></div>
      <p class="sub">Alertes calculées en direct sur tous les clients : actions échues, documents à valider depuis plus de 14 jours, alertes des pilotes IA, échecs d'agents, échéances de certification, audits des 14 prochains jours.</p><div id="oallist"></div></section>`;
  const draw = () => {
    const d = $("#odom").value, list = al.filter((a) => !d || a.domain === d);
    $("#oallist").innerHTML = list.length ? `<div class="tbl"><table><thead><tr><th>Niveau</th><th>Domaine</th><th>Client</th><th>Constat</th><th>Qui relancer</th></tr></thead><tbody>${list.map((a) => `<tr ${a.run_id ? `data-rid="${a.run_id}" class="clickable" tabindex="0"` : ""}>
      <td><span class="pill" style="background:${a.level === "alerte" ? "#c92a45" : "#7a6a75"}">${a.level === "alerte" ? "Prioritaire" : "Info"}</span></td><td>${esc(a.domain)}</td><td>${esc(a.client)}</td><td>${esc(a.message)}</td><td>${esc(a.who)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="sub">Aucune alerte. ✓</p>`;
    $$("#oallist tr[data-rid]").forEach((t) => (t.onclick = () => nav("run", +t.dataset.rid)));
  };
  $("#odom").onchange = draw; draw();
  $("#oal").onclick = () => launchOps("ops_alertes");
};

OTABS.executions = async (el) => {
  const runs = await get("/api/ops/runs?limit=150");
  el.innerHTML = `<section class="card"><h2>Dernières exécutions (${runs.length})</h2>${runs.length ? `<ul class="list">${runs.map((r) => `<li data-run-id="${r.id}"><div><b>${esc(r.agent_name)}</b> · ${esc(r.client)} · ${chip(r.standard)}<div class="sub">${esc(r.created_at)}${r.finished_at ? " → " + esc(r.finished_at.slice(11)) : ""}</div></div>${runPill(r.status)}</li>`).join("")}</ul>` : `<p class="sub">Aucune exécution.</p>`}</section>`;
  $$("[data-run-id]", el).forEach((l) => (l.onclick = () => nav("run", +l.dataset.runId)));
};

OTABS.reglages = async (el) => {
  const o = await get("/api/ops");
  el.innerHTML = `<section class="card"><h2>Réglages Kapsi Ops</h2><form id="ofm" class="form">
      <label>Nom du cabinet (en-tête des documents Ops)</label><input name="cabinet" value="${esc(o.cabinet)}" maxlength="120" required>
      <label>Passage automatique du Superviseur Ops (poste hôte allumé)</label><select name="auto">${[["off", "Désactivé"], ["quotidien", "Chaque jour à 7 h"], ["hebdomadaire", "Chaque lundi à 7 h"]].map(([k, l]) => `<option value="${k}" ${k === o.auto ? "selected" : ""}>${l}</option>`).join("")}</select>
      <label>Capacité du cabinet (jours-consultant disponibles par mois)</label><input name="capacity" type="number" min="1" max="1000" step="0.5" value="${o.capacity}">
      <p><button class="btn">Enregistrer</button></p></form></section>`;
  $("#ofm").onsubmit = async (e) => {
    e.preventDefault(); const fd = new FormData(e.target);
    await send("/api/ops/settings", { cabinet: fd.get("cabinet"), auto: fd.get("auto"), capacity: +fd.get("capacity") }, "PUT"); saved(); toast("Réglages Ops enregistrés");
  };
};
