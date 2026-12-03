/* 목표 영양소 기반 식단 추천 (자바 1차 프로젝트 심화 기능 → 웹 화면) */
boot(() => {
  Layout.render('recommend');
  const me = Layout.requireLogin();
  if (!me) return;

  const form = U.$('#recForm');
  const out = U.$('#result');
  let last = null;

  // 기본값: 한 끼(점심) 기준량과 단백질 목표
  const t = UserService.targets(me);
  form.elements.cal.value = Math.round(t.kcal * DietService.SHARE.점심);
  form.elements.protein.value = Math.round(t.grams.p * 0.4);
  form.elements.count.value = 4;

  // 한 끼 식사로 보기 어려운 분류는 기본으로 뺀다
  const EXCLUDE = ['음료 및 차류', '장류, 양념류', '젓갈류', '장아찌·절임류'];
  const drawExcludeCount = () => { U.$('#excludeCount').textContent = `${U.$$('#groupChecks input:checked').length}개 제외`; };
  U.$('#groupChecks').addEventListener('change', drawExcludeCount);
  U.$('#groupChecks').innerHTML = FoodService.groups().map((g) => `
    <div class="form-check">
      <input class="form-check-input" type="checkbox" id="ex-${U.esc(g)}" value="${U.esc(g)}" ${EXCLUDE.includes(g) ? 'checked' : ''}>
      <label class="form-check-label" for="ex-${U.esc(g)}">${U.esc(g)}</label>
    </div>`).join('') || '<span class="small-note">분류 정보가 없는 데이터입니다.</span>';
  U.$('#foodCount').textContent = U.num(FoodService.all().length);
  drawExcludeCount();

  form.addEventListener('input', (e) => UI.valid(e.target));

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const cal = Number(form.elements.cal.value);
    const protein = Number(form.elements.protein.value);
    const count = Number(form.elements.count.value);
    const errors = {};
    if (!(cal >= 100 && cal <= 3000)) errors.cal = '100~3000 사이로 입력하세요.';
    if (!(protein >= 1 && protein <= 300)) errors.protein = '1~300 사이로 입력하세요.';
    if (!(Number.isInteger(count) && count >= 1 && count <= 30)) errors.count = '1~30 사이 정수로 입력하세요.';
    if (!UI.showErrors(form, errors)) return;

    const exclude = U.$$('#groupChecks input:checked').map((i) => i.value);
    const started = performance.now();
    const r = DietService.recommendDiet(cal, protein, count, { exclude });
    const ms = performance.now() - started;
    last = r;
    draw(r, { cal, protein, count, ms });
  });

  function draw(r, input) {
    if (!r.foods.length) {
      out.innerHTML = UI.empty('조건에 맞는 음식을 찾지 못했습니다. 칼로리 상한을 늘리거나 제외 분류를 줄여보세요.');
      return;
    }
    const sum = DietService.totals(r.foods.map((f) => ({ ...f, amount: 1 })));
    const pPct = Math.min(100, (r.protein / input.protein) * 100);
    const cPct = Math.min(100, (r.calories / input.cal) * 100);

    out.innerHTML = `
      <div class="sheet">
        <div class="sheet-title">
          <span>추천 결과 ${r.achieved ? '<span class="tag leaf ms-1">목표 달성</span>' : '<span class="tag tomato ms-1">목표 미달</span>'}</span>
          <small>${U.num(r.scanned)}개 후보 · ${input.ms.toFixed(1)}ms</small>
        </div>
        <div class="row g-4 mb-3">
          <div class="col-sm-6">
            <div class="small-note">총 칼로리 (상한 ${U.num(input.cal)})</div>
            <div class="figure">${U.num(r.calories)}<span class="unit">kcal</span></div>
            <div class="meter mt-2"><span style="width:${cPct}%"></span></div>
          </div>
          <div class="col-sm-6">
            <div class="small-note">총 단백질 (목표 ${input.protein}g 이상)</div>
            <div class="figure ${r.achieved ? 'good' : 'bad'}">${U.num(r.protein, 1)}<span class="unit">g</span></div>
            <div class="meter p mt-2"><span style="width:${pPct}%"></span></div>
          </div>
        </div>
        <div class="table-wrap">
        <table class="ledger">
          <thead><tr><th>순서</th><th>음식</th><th class="num">kcal</th><th class="num">단백질</th><th class="num">효율(g/100kcal)</th></tr></thead>
          <tbody>${r.foods.map((f, i) => `
            <tr><td class="muted num">${i + 1}</td><td>${U.esc(FoodService.label(f))}${f.maker ? ` <span class="small-note">${U.esc(f.maker)}</span>` : ''}<div class="small-note">1인분 ${f.weight}${f.unit} · ${U.esc(f.group)}</div></td>
              <td class="num">${U.num(f.calories)}</td><td class="num">${U.num(f.protein, 1)}</td>
              <td class="num">${U.num((f.protein / f.calories) * 100, 1)}</td></tr>`).join('')}
          </tbody>
          <tfoot><tr><td></td><td>${r.foods.length}가지</td><td class="num">${U.num(sum.calories)}</td><td class="num">${U.num(sum.protein, 1)}</td><td></td></tr></tfoot>
        </table>
        </div>
        ${r.achieved ? '' : `<p class="callout tomato mt-3 mb-0">칼로리 상한 안에서 단백질 ${input.protein}g을 채우지 못했습니다. 음식 개수 상한(${input.count}개)을 늘리거나 칼로리 상한을 조금 올려보세요.</p>`}
        <hr class="rule">
        <form class="save-row" id="saveForm" novalidate>
          <span class="form-label mb-0">이 조합을 식단으로 저장</span>
          <input type="date" class="form-control form-control-sm" name="date" value="${U.today()}" max="${U.today()}" aria-label="날짜">
          <select class="form-select form-select-sm" name="type" aria-label="끼니">
            ${DietService.MEALS.map((m) => `<option ${m === '점심' ? 'selected' : ''}>${m}</option>`).join('')}
          </select>
          <button class="btn btn-ink btn-sm" type="submit">저장</button>
        </form>
      </div>`;

    U.$('#saveForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const f = e.target.elements;
      const res = DietService.add({
        userId: me.userId,
        date: f.date.value,
        type: f.type.value,
        memo: '추천 식단으로 저장',
        foods: last.foods.map((x) => ({ ...x, amount: 1 })),
      });
      if (!res.ok) { UI.toast(Object.values(res.errors)[0], 'error'); return; }
      UI.flash(`추천 식단을 #${res.diet.id}로 저장했습니다.`);
      location.href = `diet-detail.html?id=${res.diet.id}`;
    });
  }
});
