/* AI 코치: 식단 분석 (F316) · 운동 코칭 (F317) */
boot(() => {
  Layout.render('coach');
  const me = Layout.requireLogin();
  if (!me) return;

  let mode = U.param('mode') === 'exercise' ? 'exercise' : 'diet';
  const dateInput = U.$('#coachDate');
  // 오늘 기록이 없으면 가장 최근에 기록한 날로 시작
  const latest = DietService.getDiets(me.userId)[0];
  dateInput.value = U.param('date') || (DietService.byDate(me.userId, U.today()).length || !latest ? U.today() : latest.date);
  dateInput.max = U.today();

  function drawDiet(date) {
    const r = CoachService.dietReport(me, date);
    const mealRows = r.meals.map(({ diet, result }) => `
      <tr class="clickable" data-href="diet-detail.html?id=${diet.id}">
        <td>${UI.mealTag(diet.type)}</td>
        <td>${diet.foods.map((f) => U.esc(FoodService.label(f))).join(', ')}</td>
        <td class="num">${U.num(result.sum.calories)}</td>
        <td class="num"><span class="score-chip ${UI.scoreClass(result.score)}">${result.score}</span></td>
      </tr>`).join('');

    return `
      <div class="report">
        <div class="report-head">
          <span class="small-note">${U.prettyDate(date, true)} 식단 리포트</span>
          <div class="report-figs">
            <div><span>섭취</span><b>${U.num(r.sum.calories)}</b><small>kcal</small></div>
            <div><span>권장</span><b>${U.num(r.target.kcal)}</b><small>kcal</small></div>
            <div><span>단백질</span><b>${U.num(r.sum.protein, 0)}</b><small>/ ${r.target.grams.p}g</small></div>
          </div>
        </div>
        <div class="report-body">
          ${r.lines.map((l) => `<p>${U.esc(l)}</p>`).join('')}
          ${r.weekLine ? `<p class="week-line">${U.esc(r.weekLine)}</p>` : ''}
        </div>
        ${r.national && r.meals.length ? `
        <div class="nat-box">
          <div class="sub-title">같은 ${r.national.label} 한국인 평균과 비교</div>
          <table class="ledger nat-table">
            <thead><tr><th>영양소</th><th class="num">이 날 나</th><th class="num">평균</th><th class="nat-bar-col">평균 대비</th></tr></thead>
            <tbody>${r.national.rows.filter((x) => x.avg).map((x) => `
              <tr><td>${x.name}</td><td class="num">${U.num(x.mine)}${x.unit}</td><td class="num muted">${U.num(x.avg)}${x.unit}</td>
                <td class="nat-bar-col"><span class="nat-bar"><span style="width:${Math.min(100, x.pct / 2)}%"></span><i></i></span><span class="num small-note">${x.pct}%</span></td></tr>`).join('')}
            </tbody>
          </table>
          <p class="small-note mt-1 mb-0">출처: ${U.esc(r.national.source)}. 가운데 선이 평균(100%)입니다.</p>
        </div>` : ''}
        ${r.meals.length ? `<div class="table-wrap"><table class="ledger mt-2">
          <thead><tr><th>끼니</th><th>음식</th><th class="num">kcal</th><th class="num">점수</th></tr></thead>
          <tbody>${mealRows}</tbody></table></div>` : `<a class="btn btn-ink mt-2" href="diet-form.html?date=${date}">이 날 식단 기록하기</a>`}
      </div>`;
  }

  function drawExercise(date) {
    const p = CoachService.exercisePlan(me, date);
    const headline = p.surplus > 0
      ? `권장량보다 <b class="bad">${U.num(p.surplus)}kcal</b> 더 먹었습니다. 아래 운동 중 하나로 덜어낼 수 있어요.`
      : `오늘은 권장량 안쪽입니다(${U.num(p.eaten)} / ${U.num(p.target)}kcal). ${UserService.GOALS[me.goal].label} 목표에 맞춰 ${U.num(p.burn)}kcal 정도 움직여 보세요.`;
    return `
      <div class="report">
        <div class="report-body"><p>${headline}</p></div>
        <div class="table-wrap">
        <table class="ledger">
          <thead><tr><th>운동</th><th class="num">강도(MET)</th><th class="num">분당 소모</th><th class="num">${U.num(p.burn)}kcal까지</th></tr></thead>
          <tbody>${p.options.map((o, i) => `
            <tr ${i === 0 ? 'class="pick"' : ''}>
              <td>${U.esc(o.name)}${i === 0 ? ' <span class="tag leaf">가장 짧음</span>' : ''}</td>
              <td class="num">${o.met}</td>
              <td class="num">${o.perMin} kcal</td>
              <td class="num"><b>${o.minutes}분</b></td>
            </tr>`).join('')}
          </tbody>
        </table>
        </div>
        <p class="small-note mt-2">소모량 = MET × 3.5 × 체중(${me.weight}kg) ÷ 200 × 시간(분). 5분 단위로 올림했습니다.</p>
        <div class="row g-3 mt-1">
          <div class="col-md-7">
            <div class="sub-title">${UserService.GOALS[me.goal].label}을 위한 주간 루틴</div>
            <ol class="routine">${p.routines.map((r) => `<li>${U.esc(r)}</li>`).join('')}</ol>
          </div>
          <div class="col-md-5">
            ${p.cautions.length ? `<div class="callout tomato">${p.cautions.map(U.esc).join('<br>')}</div>` : ''}
          </div>
        </div>
      </div>`;
  }

  function draw() {
    U.$$('#modeTabs [data-mode]').forEach((b) => b.classList.toggle('active', b.dataset.mode === mode));
    const date = dateInput.value || U.today();
    U.$('#localReport').innerHTML = mode === 'diet' ? drawDiet(date) : drawExercise(date);
    U.$('#promptBox').value = CoachService.buildPrompt(me, date, mode);
    U.$('#aiAnswer').hidden = true;
  }

  U.$('#modeTabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mode]');
    if (!b) return;
    mode = b.dataset.mode;
    history.replaceState(null, '', `coach.html?mode=${mode}`);
    draw();
  });
  dateInput.addEventListener('change', () => {
    if (dateInput.value > U.today()) dateInput.value = U.today();
    draw();
  });
  U.$('#localReport').addEventListener('click', (e) => {
    const tr = e.target.closest('tr[data-href]');
    if (tr) location.href = tr.dataset.href;
  });

  // ---------- 생성형 AI 연결 ----------
  const keyInput = U.$('#apiKey');
  const modelInput = U.$('#model');
  try {
    keyInput.value = sessionStorage.getItem('nn.apiKey') || '';
    modelInput.value = sessionStorage.getItem('nn.model') || modelInput.value;
  } catch (e) { /* noop */ }

  U.$('#aiForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const apiKey = keyInput.value.trim();
    const model = modelInput.value.trim();
    if (!apiKey) { UI.invalid(keyInput, 'API 키를 입력하세요.'); return; }
    if (!model) { UI.invalid(modelInput, '모델 이름을 입력하세요.'); return; }
    UI.valid(keyInput); UI.valid(modelInput);
    try {
      sessionStorage.setItem('nn.apiKey', apiKey);
      sessionStorage.setItem('nn.model', model);
    } catch (err) { /* noop */ }

    const btn = U.$('#askBtn');
    const answer = U.$('#aiAnswer');
    btn.disabled = true;
    btn.textContent = '답변을 기다리는 중…';
    answer.hidden = false;
    answer.className = 'ai-answer loading';
    answer.textContent = '생성형 AI가 기록을 읽고 있습니다.';
    try {
      const text = await CoachService.askClaude({ apiKey, model, prompt: U.$('#promptBox').value });
      answer.className = 'ai-answer';
      answer.textContent = text;
    } catch (err) {
      answer.className = 'ai-answer error';
      answer.textContent = `${err.message}\n\nAPI 키와 모델 이름을 확인하세요. 네트워크가 막힌 환경이면 위의 기본 리포트를 사용하세요.`;
    } finally {
      btn.disabled = false;
      btn.textContent = 'AI에게 물어보기';
    }
  });

  U.$('#forgetKey').addEventListener('click', () => {
    keyInput.value = '';
    try { sessionStorage.removeItem('nn.apiKey'); } catch (e) { /* noop */ }
    UI.toast('저장된 API 키를 지웠습니다.');
  });

  U.$('#copyPrompt').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(U.$('#promptBox').value);
      UI.toast('프롬프트를 복사했습니다. 다른 AI 채팅에 붙여 넣어도 됩니다.');
    } catch (e) {
      U.$('#promptBox').select();
      UI.toast('복사 권한이 없어 텍스트를 선택해 두었습니다.');
    }
  });

  draw();
});
