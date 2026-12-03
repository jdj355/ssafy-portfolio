/* 첫 화면: 비로그인 → 소개 / 로그인 → 오늘의 식단 */
boot(() => {
  const me = Layout.render('home');
  const guest = U.$('#guestView');
  const dash = U.$('#dashView');

  if (!me) {
    guest.hidden = false;
    U.$('#todayLine').textContent = U.prettyDate(U.today(), true);
    return;
  }
  dash.hidden = false;

  let date = U.param('date') || U.today();
  if (date > U.today()) date = U.today();
  let chart = null;

  function drawHead() {
    const isToday = date === U.today();
    U.$('#dashTitle').textContent = isToday ? '오늘의 식단' : `${U.prettyDate(date)}의 식단`;
    U.$('#dashSub').textContent = `${me.name}님 · ${UserService.GOALS[me.goal].label} 중`;
    U.$('#datePick').value = date;
    U.$('#datePick').max = U.today();
    U.$('#nextDay').disabled = isToday;
    U.$('#goToday').hidden = isToday;
  }

  function drawSummary() {
    const t = UserService.targets(me);
    const sum = DietService.dayTotals(me.userId, date);
    const kcal = Math.round(sum.calories);
    const left = t.kcal - kcal;
    const pct = Math.min(100, (kcal / t.kcal) * 100);

    U.$('#kcalBox').innerHTML = `
      <div class="kcal-top">
        <div>
          <div class="small-note">먹은 칼로리</div>
          <div class="figure">${U.num(kcal)}<span class="unit">/ ${U.num(t.kcal)} kcal</span></div>
        </div>
        <div class="kcal-left ${left < 0 ? 'bad' : ''}">
          ${left >= 0 ? `<span>남은 양</span><b>${U.num(left)}</b>` : `<span>초과</span><b>+${U.num(-left)}</b>`}
        </div>
      </div>
      <div class="meter ${left < 0 ? 'over' : ''}" role="progressbar" aria-valuenow="${Math.round(pct)}" aria-valuemin="0" aria-valuemax="100"><span style="width:${pct}%"></span></div>
      <div class="macros">
        ${[['c', '탄수화물', sum.carbs], ['p', '단백질', sum.protein], ['f', '지방', sum.fat]].map(([k, label, g]) => {
          const goalG = t.grams[k];
          const w = Math.min(100, (g / goalG) * 100);
          return `<div class="macro-row">
            <span class="label"><i class="dot ${k}"></i>${label}</span>
            <div class="meter ${k}"><span style="width:${w}%"></span></div>
            <span class="val"><b>${U.num(g)}</b> / ${goalG}g</span>
          </div>`;
        }).join('')}
      </div>`;
  }

  function drawMeals() {
    const diets = DietService.byDate(me.userId, date);
    const box = U.$('#mealList');
    const latest = DietService.getDiets(me.userId).find((d) => d.date < date);
    U.$('#latestHint').innerHTML = !diets.length && latest
      ? `이 날은 기록이 없습니다. 가장 최근 기록은 <a href="#" data-date="${latest.date}">${U.prettyDate(latest.date, true)}</a>입니다.`
      : '';
    const rows = DietService.MEALS.map((type) => {
      const list = diets.filter((d) => d.type === type);
      const add = `<a class="add-meal" href="diet-form.html?date=${date}&type=${encodeURIComponent(type)}">+ ${type} 기록</a>`;
      if (!list.length) {
        return `<div class="meal-block empty-meal">
          <div class="meal-head">${UI.mealTag(type)}<span class="muted">기록 없음</span>${add}</div>
        </div>`;
      }
      return list.map((d) => {
        const a = DietService.analyze(d.foods, d.type, me);
        return `<div class="meal-block">
          <div class="meal-head">
            ${UI.mealTag(type)}
            <a class="meal-title" href="diet-detail.html?id=${d.id}">${d.foods.map((f) => U.esc(FoodService.label(f))).join(', ')}</a>
            <span class="meal-kcal num">${U.num(a.sum.calories)} kcal</span>
            <span class="score-chip ${UI.scoreClass(a.score)}" title="분석 점수">${a.score}점</span>
          </div>
          ${d.memo ? `<p class="meal-memo">${U.esc(d.memo)}</p>` : ''}
        </div>`;
      }).join('');
    }).join('');
    box.innerHTML = rows;
  }

  // 코치 한마디: AI 코치 페이지의 규칙 기반 리포트 요약
  function drawAdvice() {
    const r = CoachService.dietReport(me, date);
    U.$('#adviceBox').innerHTML = r.lines.map((l) => `<p>${U.esc(l)}</p>`).join('')
      + `<a class="small-note" href="coach.html">AI 코치에서 자세히 보기 ›</a>`;
  }

  function drawWeek() {
    const t = UserService.targets(me);
    const week = CoachService.weekKcal(me, date);
    const ctx = U.$('#weekChart');
    if (!window.Chart) {
      // 오프라인 등으로 Chart.js를 못 불러온 경우: 숫자 목록으로 대신 보여준다
      ctx.parentElement.innerHTML = `<ul class="line-list">${week.map((w) => `<li class="d-flex justify-content-between"><span>${U.prettyDate(w.date)}</span><span class="num">${U.num(w.kcal)} kcal</span></li>`).join('')}</ul>`;
      return;
    }
    const data = {
      labels: week.map((w) => `${Number(w.date.slice(5, 7))}/${Number(w.date.slice(8))}`),
      datasets: [{
        data: week.map((w) => w.kcal),
        backgroundColor: week.map((w) => (w.date === date ? '#1d1f1b' : (w.kcal > t.kcal ? '#c2452b' : '#c9c3b4'))),
        borderRadius: 1,
        barPercentage: 0.62,
      }],
    };
    if (chart) chart.destroy();
    chart = new Chart(ctx, {
      type: 'bar',
      data,
      options: {
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (c) => ` ${U.num(c.raw)} kcal` } },
        },
        scales: {
          y: { beginAtZero: true, suggestedMax: t.kcal * 1.2, grid: { color: '#e7e2d6' }, border: { display: false }, ticks: { maxTicksLimit: 4 } },
          x: { grid: { display: false } },
        },
        onClick: (_, els) => {
          if (els.length) { date = week[els[0].index].date; refresh(); }
        },
      },
      plugins: [{
        id: 'goalLine',
        afterDatasetsDraw(c) {
          const y = c.scales.y.getPixelForValue(t.kcal);
          const { left, right } = c.chartArea;
          const g = c.ctx;
          g.save();
          g.strokeStyle = '#1d1f1b';
          g.setLineDash([4, 4]);
          g.beginPath(); g.moveTo(left, y); g.lineTo(right, y); g.stroke();
          g.setLineDash([]);
          g.fillStyle = '#4e5149';
          g.font = '11px Pretendard, sans-serif';
          g.textAlign = 'right';
          g.fillText(`권장 ${U.num(t.kcal)}`, right, y - 5);
          g.restore();
        },
      }],
    });
    const recorded = week.filter((w) => w.meals);
    const avg = recorded.length ? Math.round(recorded.reduce((s, w) => s + w.kcal, 0) / recorded.length) : 0;
    U.$('#weekNote').textContent = recorded.length ? `기록한 ${recorded.length}일 평균 ${U.num(avg)} kcal` : '이번 주 기록이 없습니다';
  }

  function drawSide() {
    const mine = ChallengeService.joinedBy(me.userId).filter((c) => ChallengeService.status(c) !== 'ended');
    U.$('#myChallenges').innerHTML = mine.length
      ? mine.map((c) => {
        const p = ChallengeService.progress(c, me.userId);
        const t = ChallengeService.TYPES[c.type];
        const now = ChallengeService.todayValue(c, me.userId);
        return `<li>
          <div class="d-flex justify-content-between gap-2">
            <a href="challenge.html?id=${c.id}">${U.esc(c.title)}</a>
            <span class="small-note num">${p.done}/${p.total}${p.unit}</span>
          </div>
          <div class="meter mt-2"><span style="width:${p.pct}%"></span></div>
          <div class="small-note mt-1">${ChallengeService.goalText(c)}${now !== null ? ` · 오늘 ${U.num(now)}${t.unit}` : ''}</div>
        </li>`;
      }).join('')
      : '<li class="muted">참여 중인 챌린지가 없습니다. <a href="challenges.html">둘러보기</a></li>';

    const posts = BoardService.listPosts().slice(0, 4);
    U.$('#recentPosts').innerHTML = posts.map((p) => `
      <li><a href="post.html?id=${p.id}">${U.esc(p.title)}</a>
        <div class="small-note">${BoardService.BOARDS[p.category] || U.esc(p.category)} · ${U.esc(p.author)} · ${U.esc(p.date)}</div></li>`).join('');
  }

  function refresh() {
    history.replaceState(null, '', date === U.today() ? 'index.html' : `index.html?date=${date}`);
    drawHead();
    drawSummary();
    drawMeals();
    drawAdvice();
    drawWeek();
  }

  U.$('#latestHint').addEventListener('click', (e) => {
    const a = e.target.closest('a[data-date]');
    if (!a) return;
    e.preventDefault();
    date = a.dataset.date;
    refresh();
  });
  U.$('#prevDay').addEventListener('click', () => { date = U.addDays(date, -1); refresh(); });
  U.$('#nextDay').addEventListener('click', () => { if (date < U.today()) { date = U.addDays(date, 1); refresh(); } });
  U.$('#goToday').addEventListener('click', () => { date = U.today(); refresh(); });
  U.$('#datePick').addEventListener('change', (e) => {
    if (!e.target.value) return;
    date = e.target.value > U.today() ? U.today() : e.target.value;
    refresh();
  });

  if (window.Chart) {
    Chart.defaults.font.family = 'Pretendard, sans-serif';
    Chart.defaults.color = '#868980';
  }
  refresh();
  drawSide();
});
