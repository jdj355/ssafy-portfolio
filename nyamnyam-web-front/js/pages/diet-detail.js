/* 식단 상세 조회 (F302) + 식단 분석 (F305) */
boot(() => {
  Layout.render('diets');
  const me = Layout.requireLogin();
  if (!me) return;

  const id = U.param('id');
  const diet = DietService.getDiet(id);
  if (!diet || diet.userId !== me.userId) {
    U.$('#detail').innerHTML = UI.empty(`${U.esc(id || '')}번 식단을 찾을 수 없습니다.`, '<a class="btn btn-line" href="diets.html">목록으로</a>');
    return;
  }

  const a = DietService.analyze(diet.foods, diet.type, me);

  U.$('#title').innerHTML = `${U.prettyDate(diet.date)} ${UI.mealTag(diet.type)}`;
  U.$('#sub').textContent = `#${diet.id} · ${U.stamp(diet.createdAt)} 기록${diet.updatedAt ? ` · ${U.stamp(diet.updatedAt)} 수정` : ''}`;
  U.$('#editBtn').href = `diet-form.html?id=${diet.id}`;
  U.$('#shareBtn').href = `post-form.html?board=review&dietId=${diet.id}`;

  U.$('#foodRows').innerHTML = diet.foods.map((f) => `
    <tr>
      <td>${U.esc(FoodService.label(f))}${f.weight ? `<div class="small-note">1인분 ${f.weight}g</div>` : ''}</td>
      <td class="num">${f.amount}</td>
      <td class="num">${U.num(f.calories * f.amount)}</td>
      <td class="num">${U.num(f.protein * f.amount, 1)}</td>
      <td class="num">${U.num(f.carbs * f.amount, 1)}</td>
      <td class="num">${U.num(f.fat * f.amount, 1)}</td>
    </tr>`).join('');
  U.$('#foodTotal').innerHTML = `
    <td>합계</td><td></td>
    <td class="num">${U.num(a.sum.calories)}</td>
    <td class="num">${U.num(a.sum.protein, 1)}</td>
    <td class="num">${U.num(a.sum.carbs, 1)}</td>
    <td class="num">${U.num(a.sum.fat, 1)}</td>`;
  U.$('#memo').innerHTML = diet.memo ? `<p class="memo-text">${U.esc(diet.memo)}</p>` : '';

  // 점수
  U.$('#scoreBox').innerHTML = `
    <div class="stamp ${UI.scoreClass(a.score)}"><b>${a.score}</b><span>${a.grade}</span></div>
    <dl class="score-parts">
      <div><dt>칼로리</dt><dd>${a.parts.kcal}<small>/40</small></dd></div>
      <div><dt>탄수화물</dt><dd>${a.parts.c}<small>/20</small></dd></div>
      <div><dt>단백질</dt><dd>${a.parts.p}<small>/20</small></dd></div>
      <div><dt>지방</dt><dd>${a.parts.f}<small>/20</small></dd></div>
    </dl>`;

  const kcalPct = Math.min(150, (a.sum.calories / a.mealKcal) * 100);
  U.$('#kcalLine').innerHTML = `
    <div class="d-flex justify-content-between small-note mb-1">
      <span>${diet.type} 기준량 ${U.num(a.mealKcal)}kcal</span>
      <span>${Math.round((a.sum.calories / a.mealKcal) * 100)}%</span>
    </div>
    <div class="meter ${a.sum.calories > a.mealKcal * 1.15 ? 'over' : ''}">
      <span style="width:${(kcalPct / 150) * 100}%"></span>
      <i class="mark" style="left:${(100 / 150) * 100}%"></i>
    </div>`;

  // 비율 표
  U.$('#ratioRows').innerHTML = [['c', '탄수화물'], ['p', '단백질'], ['f', '지방']].map(([k, label]) => {
    const d = Math.round(a.ratio[k] - a.target[k]);
    return `<tr>
      <td><i class="dot ${k}"></i>${label}</td>
      <td class="num">${Math.round(a.ratio[k])}%</td>
      <td class="num muted">${a.target[k]}%</td>
      <td class="num ${Math.abs(d) > 8 ? 'bad' : ''}">${d > 0 ? '+' : ''}${d}%p</td>
    </tr>`;
  }).join('');

  U.$('#notes').innerHTML = a.notes.map((n) => `<li>${U.esc(n)}</li>`).join('');

  // 도넛 차트 (Chart.js를 못 불러오면 표만 보여준다)
  if (window.Chart) {
    Chart.defaults.font.family = 'Pretendard, sans-serif';
    new Chart(U.$('#ratioChart'), {
      type: 'doughnut',
      data: {
        labels: ['탄수화물', '단백질', '지방'],
        datasets: [
          { label: '이 식사', data: [a.ratio.c, a.ratio.p, a.ratio.f].map(Math.round), backgroundColor: ['#c99a35', '#3c6a46', '#c2452b'], borderColor: '#fffdf8', borderWidth: 2 },
          { label: '목표', data: [a.target.c, a.target.p, a.target.f], backgroundColor: ['#ead9b1', '#c2d3be', '#ebc0b5'], borderColor: '#fffdf8', borderWidth: 2 },
        ],
      },
      options: {
        cutout: '42%',
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (c) => ` ${c.dataset.label} ${c.label} ${c.raw}%` } },
        },
      },
    });
  } else {
    U.$('.donut').hidden = true;
  }

  U.$('#deleteBtn').addEventListener('click', async () => {
    const ok = await UI.confirm(`#${diet.id} 식단 기록을 삭제할까요? 되돌릴 수 없습니다.`, { title: '식단 삭제', okText: '삭제', danger: true });
    if (!ok) return;
    DietService.deleteDiet(diet.id);
    UI.flash(`#${diet.id} 식단을 삭제했습니다.`);
    location.href = 'diets.html';
  });
});
