// 복약 플래너 프론트엔드 (F3018, F3019) — 모든 데이터는 백엔드 API 에서 가져온다.
// 백엔드 주소: 기본 8000. 다른 포트면 index.html?api=http://localhost:8001 처럼 연다.
const API = (new URLSearchParams(location.search).get("api") || "http://localhost:8000") + "/api";
let sessionId = null;
let lastConditions = {};

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const res = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (res.status === 204) return null;
  let body = null;
  try { body = await res.json(); } catch { /* 본문 없음 */ }
  if (!res.ok) {
    // 오류 상세(스택 · 내부 메시지)는 보여 주지 않는다 (NF3002)
    const msg = res.status === 422 ? "입력 형식이 올바르지 않습니다." : (body && typeof body.detail === "string" ? body.detail : "요청을 처리하지 못했습니다.");
    throw new Error(msg);
  }
  return body;
}

// 아주 작은 마크다운: 굵게 · 목록 · 인용 · 줄바꿈 (먼저 이스케이프한다)
function md(text) {
  const lines = esc(text).split("\n");
  let html = "", inList = false;
  for (let line of lines) {
    line = line.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    const li = line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)/);
    if (li) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${li[1]}</li>`; continue; }
    if (inList) { html += "</ul>"; inList = false; }
    if (line.startsWith("&gt; ")) html += `<blockquote>${line.slice(5)}</blockquote>`;
    else if (line.trim()) html += `<div>${line}</div>`;
  }
  return html + (inList ? "</ul>" : "");
}

// ── 탭 ───────────────────────────────────────────────────────
document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === b));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("hidden", v.id !== "view-" + b.dataset.view));
  if (b.dataset.view === "plans") loadPlans();
  if (b.dataset.view === "logs") loadSessions();
}));

// ── 상태 (키 누락 안내) ──────────────────────────────────────
async function loadStatus() {
  const banner = $("#keyBanner");
  try {
    const s = await api("/status");
    $("#disclaimer").textContent = "⚠️ " + s.disclaimer;
    const missing = Object.entries(s.keys).filter(([, v]) => !v).map(([k]) => k);
    if (missing.length) {
      banner.className = "banner";
      banner.innerHTML = `API 키가 설정되지 않았습니다: <b>${missing.map(esc).join(", ")}</b> — 프로젝트 폴더의 <code>.env</code>에 값을 넣고 서버를 다시 시작하세요. 키가 없는 기능은 안내만 표시됩니다.`;
    } else banner.classList.add("hidden");
  } catch {
    banner.className = "banner";
    banner.textContent = "백엔드 서버에 연결하지 못했습니다. backend 폴더에서 uvicorn api.main:app --port 8000 을 실행했는지 확인하세요.";
  }
}

// ── 대화 ─────────────────────────────────────────────────────
function addMsg(cls, html) {
  const d = document.createElement("div");
  d.className = "msg " + cls;
  d.innerHTML = html;
  $("#messages").appendChild(d);
  $("#messages").scrollTop = $("#messages").scrollHeight;
  return d;
}

$("#composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("#input").value.trim();
  if (!text) return;
  $("#input").value = "";
  addMsg("user", esc(text));
  const pending = addMsg("bot", '<span class="typing">분석 · 계획 · Tool 호출 중</span>');
  $("#send").disabled = true;
  $("#trace").innerHTML = '<li class="muted typing">처리 중</li>';
  try {
    const r = await api("/chat", { method: "POST", body: JSON.stringify({ message: text, session_id: sessionId }) });
    sessionId = r.session_id;
    lastConditions = r.conditions || {};
    $("#sessionInfo").textContent = `세션 ${r.session_id} · 실행 ${r.run_id} · 의도 ${r.intent} · ${(r.duration_ms / 1000).toFixed(1)}초 · 재계획 ${r.replan_count}회`;
    pending.innerHTML = renderAnswer(r);
    pending.classList.toggle("error", !!r.notice);
    bindSaveButtons(pending, r);
    renderTrace($("#trace"), r.trace);
  } catch (err) {
    pending.classList.add("error");
    pending.textContent = err.message;
    $("#trace").innerHTML = '<li class="tool fail">요청 실패</li>';
  } finally {
    $("#send").disabled = false;
    $("#input").focus();
  }
});

$("#newSession").addEventListener("click", () => {
  sessionId = null; lastConditions = {};
  $("#messages").innerHTML = "";
  addMsg("bot", "새 대화를 시작합니다.");
  $("#trace").innerHTML = ""; $("#sessionInfo").textContent = "세션 없음";
});

function renderAnswer(r) {
  let html = md(r.answer);
  if (r.tool_failures?.length && !r.notice) {
    html += `<div class="meta">⚠️ 일부 Tool 실패: ${r.tool_failures.map((f) => `${esc(f.tool)}(${esc(f.code)})`).join(", ")} — 나머지 결과로 답했습니다.</div>`;
  }
  if (r.recommendations?.length) {
    html += '<div class="cards">' + r.recommendations.map((c) => `
      <div class="card">
        <h4>${c.no}. ${esc(c.name)}</h4>
        <ul>${(c.checks || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        ${c.pharmacy ? `<div class="hint">🏥 ${esc(c.pharmacy.name)} · ${c.pharmacy.distance_m}m · ${esc(c.pharmacy.open || "?")}~${esc(c.pharmacy.close || "?")} · 늦어도 ${esc(c.pharmacy.latest_arrival || "?")} 도착</div>` : ""}
        <div class="row"><span class="hint">근거: ${(c.evidence || []).map(esc).join(", ")}</span>
          <button class="small" data-save="${c.no}">계획으로 저장</button></div>
      </div>`).join("") + "</div>";
  }
  if (r.saved?.overlaps?.length) html += `<div class="meta">겹치는 계획 ${r.saved.overlaps.length}건 — 계획 관리에서 확인하세요.</div>`;
  return html;
}

function bindSaveButtons(el, r) {
  el.querySelectorAll("[data-save]").forEach((b) => b.addEventListener("click", async () => {
    const c = r.recommendations.find((x) => String(x.no) === b.dataset.save);
    const start = r.conditions.visit_time || new Date().toTimeString().slice(0, 5);
    let end = null;
    if (c.interval_h) {
      const [h, m] = start.split(":").map(Number);
      const t = (h * 60 + m + c.interval_h * 60) % 1440;
      end = `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
    }
    try {
      const out = await api("/plans", { method: "POST", body: JSON.stringify({
        drug_name: c.name, item_id: c.item_id, ingredients: c.ingredients || [],
        plan_date: r.conditions.visit_date || new Date().toISOString().slice(0, 10),
        start_time: start, end_time: end, pharmacy: c.pharmacy?.name || null,
        memo: "대화 추천에서 저장", session_id: r.session_id }) });
      b.disabled = true; b.textContent = `저장됨 #${out.plan.plan_id}`;
      if (out.overlaps.length) addMsg("bot", overlapHtml(out.overlaps));
    } catch (err) { addMsg("bot error", esc(err.message)); }
  }));
}

function overlapHtml(overlaps) {
  return "⚠️ 같은 날짜에 시간이 겹치는 계획이 있습니다 (저장은 됐습니다):<ul>" + overlaps.map((o) =>
    `<li>#${o.plan_id} ${esc(o.drug_name)} ${esc(o.start_time)}${o.end_time ? "~" + esc(o.end_time) : ""}${o.same_ingredients.length ? ` — <b>같은 성분: ${o.same_ingredients.map(esc).join(", ")}</b>` : ""}</li>`).join("") + "</ul>";
}

// ── 실행 과정 표시 (F3019) ───────────────────────────────────
const STAGE_KO = { analyze: "의도 분석", plan: "계획 수립", execute: "Tool 실행", judge: "제약 판단", replan: "재계획", respond: "최종 응답" };

function renderTrace(ol, events) {
  ol.innerHTML = "";
  for (const e of events) {
    const p = e.payload || {};
    let cls = "", text = "", detail = "";
    switch (e.type) {
      case "run_start": cls = "run"; text = "▶ 실행 시작"; break;
      case "run_end": cls = "run"; text = `■ 실행 종료 (${p.duration_ms}ms)`; break;
      case "stage_start": cls = "stage"; text = `${STAGE_KO[e.stage] || e.stage}`; break;
      case "stage_end":
        if (e.stage === "analyze" && p.intent) { cls = "decision"; text = `의도: ${p.intent}`; detail = `추출 ${JSON.stringify(p.extracted || {})}${p.missing?.length ? " · 부족: " + p.missing.join(", ") : ""}`; }
        else continue;
        break;
      case "tool_call": cls = "tool"; text = `🔧 ${p.tool}`; detail = JSON.stringify(p.args); break;
      case "tool_result": cls = "tool" + (p.ok ? "" : " fail"); text = `${p.ok ? "✔" : "✖"} ${p.tool} 결과 <span class="t">${p.duration_ms}ms</span>`; detail = p.ok ? JSON.stringify(p.summary || {}) : `${p.code}: ${p.message}`; break;
      case "decision":
        cls = "decision";
        if (p.kind === "intent") { text = `🧠 판단: ${p.intent}`; detail = p.reason; }
        else if (p.kind === "plan") { text = `📋 계획 ${p.llm ? "(LLM)" : "(규칙)"}`; detail = (p.steps || []).map((s) => s.tool).join(" → ") + (p.reason ? ` · ${p.reason}` : ""); }
        else if (p.kind === "constraint") { text = `⚖️ 제약 판단: ${p.satisfied ? "충족" : "미충족"}`; detail = `약 ${p.drugs_passed}/${p.drugs_judged} 통과 · 약국 ${p.pharmacies_passed}/${p.pharmacies_judged} 통과`; }
        else if (p.kind === "reuse") { text = `♻️ 재사용: ${p.tool}`; detail = p.item_id; }
        else { text = `판단: ${p.kind}`; detail = JSON.stringify(p); }
        break;
      case "replan": cls = "replan"; text = `🔁 재계획 ${p.count}회차`; detail = (p.reasons || []).join(" / "); break;
      case "error": cls = "tool fail"; text = `오류 (${e.stage})`; break;
      default: text = e.type;
    }
    const li = document.createElement("li");
    li.className = cls;
    li.innerHTML = `${text}${detail ? `<span class="detail">${esc(detail)}</span>` : ""}`;
    ol.appendChild(li);
  }
}

// ── 계획 관리 (F3015, F3016) ─────────────────────────────────
async function loadPlans() {
  const tbody = $("#planRows");
  try {
    const plans = await api("/plans");
    tbody.innerHTML = plans.length ? plans.map((p) => `
      <tr data-id="${p.plan_id}">
        <td>${p.plan_id}</td>
        <td><input name="drug_name" value="${esc(p.drug_name)}"></td>
        <td><input name="plan_date" type="date" value="${esc(p.plan_date)}"></td>
        <td><input name="start_time" type="time" value="${esc(p.start_time)}"></td>
        <td><input name="end_time" type="time" value="${esc(p.end_time || "")}"></td>
        <td><input name="pharmacy" value="${esc(p.pharmacy || "")}"></td>
        <td><input name="memo" value="${esc(p.memo || "")}"></td>
        <td class="muted">${esc(p.created_at.replace("T", " "))}</td>
        <td class="actions"><button class="small" data-act="save">수정</button><button class="small danger" data-act="del">삭제</button></td>
      </tr>`).join("") : '<tr><td colspan="9" class="muted">저장한 계획이 없습니다.</td></tr>';
  } catch (err) { tbody.innerHTML = `<tr><td colspan="9">${esc(err.message)}</td></tr>`; }
}

$("#planRows").addEventListener("click", async (e) => {
  const act = e.target.dataset.act;
  if (!act) return;
  const tr = e.target.closest("tr"), id = tr.dataset.id;
  const notice = $("#planNotice");
  try {
    if (act === "del") {
      if (!confirm(`계획 #${id}을 삭제할까요?`)) return;
      await api(`/plans/${id}`, { method: "DELETE" });
      notice.className = "banner info"; notice.textContent = `계획 #${id}을 삭제했습니다.`;
    } else {
      const body = {};
      tr.querySelectorAll("input").forEach((i) => { body[i.name] = i.value || null; });
      const out = await api(`/plans/${id}`, { method: "PUT", body: JSON.stringify(body) });
      notice.className = out.overlaps.length ? "banner warn" : "banner info";
      notice.innerHTML = `계획 #${id}을 수정했습니다.` + (out.overlaps.length ? " " + overlapHtml(out.overlaps) : "");
    }
    loadPlans();
  } catch (err) { notice.className = "banner"; notice.textContent = err.message; }
});

$("#planForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target));
  for (const k in body) if (!body[k]) body[k] = null;
  const notice = $("#planNotice");
  try {
    const out = await api("/plans", { method: "POST", body: JSON.stringify(body) });
    notice.className = out.overlaps.length ? "banner warn" : "banner info";
    notice.innerHTML = `계획 #${out.plan.plan_id}을 저장했습니다.` + (out.overlaps.length ? " " + overlapHtml(out.overlaps) : "");
    e.target.reset();
    loadPlans();
  } catch (err) { notice.className = "banner"; notice.textContent = err.message; }
});
$("#reloadPlans").addEventListener("click", loadPlans);

// ── 실행 로그 (F3014, F3020) ─────────────────────────────────
let currentLog = null;
async function loadSessions() {
  const ul = $("#sessions");
  try {
    const list = await api("/logs");
    ul.innerHTML = list.length ? list.map((s) => `<li data-sid="${esc(s.session_id)}" class="${s.session_id === currentLog ? "active" : ""}">
      <b>${esc(s.session_id)}</b><br><span class="muted">실행 ${s.runs}회 · 이벤트 ${s.events}개 · ${esc(s.last_at.replace("T", " "))}</span></li>`).join("")
      : '<li class="muted">실행 로그가 없습니다.</li>';
  } catch (err) { ul.innerHTML = `<li>${esc(err.message)}</li>`; }
}

$("#sessions").addEventListener("click", async (e) => {
  const li = e.target.closest("[data-sid]");
  if (!li) return;
  currentLog = li.dataset.sid;
  loadSessions();
  const log = await api(`/logs/${currentLog}`);
  $("#logTitle").textContent = `세션 ${currentLog}`;
  $("#deleteLog").classList.remove("hidden");
  $("#verdicts").innerHTML = log.verdicts.map((v) => `<div class="verdict ${v.status}">
    실행 ${esc(v.run_id)} · 판정 <b>${esc(v.status)}</b>${v.warnings.length ? " — " + v.warnings.map((w) => esc(`[${w.rule}] ${w.detail}`)).join(" / ") : ""}
    ${v.diagnosis ? `<div class="diag">🩺 진단(LLM): ${esc(v.diagnosis)}</div>` : ""}</div>`).join("");
  renderTrace($("#logEvents"), log.events);
});

$("#deleteLog").addEventListener("click", async () => {
  if (!currentLog || !confirm(`세션 ${currentLog}의 실행 로그를 삭제할까요?`)) return;
  await api(`/logs/${currentLog}`, { method: "DELETE" });
  currentLog = null;
  $("#logEvents").innerHTML = ""; $("#verdicts").innerHTML = ""; $("#logTitle").textContent = "상세";
  $("#deleteLog").classList.add("hidden");
  loadSessions();
});
$("#reloadLogs").addEventListener("click", loadSessions);

loadStatus();
