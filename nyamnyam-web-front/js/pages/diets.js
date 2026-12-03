/* 식단 전체 조회 (F302) + 삭제 (F304) */
boot(() => {
  Layout.render('diets');
  const me = Layout.requireLogin();
  if (!me) return;

  const filter = U.$('#filterForm');
  const body = U.$('#dietRows');

  function currentFilter() {
    return {
      from: filter.elements.from.value,
      to: filter.elements.to.value,
      type: filter.elements.type.value,
      q: filter.elements.q.value.trim(),
    };
  }

  function draw() {
    const f = currentFilter();
    const all = DietService.getDiets(me.userId);
    const list = all.filter((d) => (!f.from || d.date >= f.from)
      && (!f.to || d.date <= f.to)
      && (!f.type || d.type === f.type)
      && (!f.q || d.foods.some((x) => x.name.includes(f.q)) || (d.memo || '').includes(f.q)));

    U.$('#countLine').textContent = list.length === all.length
      ? `전체 ${list.length}건`
      : `${all.length}건 중 ${list.length}건`;

    if (!all.length) {
      body.innerHTML = `<tr><td colspan="7">${UI.empty('아직 기록한 식단이 없습니다.', '<a class="btn btn-ink" href="diet-form.html">첫 식사 기록하기</a>')}</td></tr>`;
      return;
    }
    if (!list.length) {
      body.innerHTML = `<tr><td colspan="7">${UI.empty('조건에 맞는 식단이 없습니다.')}</td></tr>`;
      return;
    }

    let lastDate = '';
    body.innerHTML = list.map((d) => {
      const a = DietService.analyze(d.foods, d.type, me);
      const names = d.foods.map((x) => FoodService.label(x));
      const summary = names.length > 2 ? `${names.slice(0, 2).join(', ')} 외 ${names.length - 2}` : names.join(', ');
      let group = '';
      if (d.date !== lastDate) {
        lastDate = d.date;
        const day = DietService.dayTotals(me.userId, d.date);
        group = `<tr class="group-row"><td colspan="5">${U.prettyDate(d.date)}</td><td colspan="2" class="num small-note">하루 ${U.num(day.calories)} kcal</td></tr>`;
      }
      return `${group}
        <tr class="clickable" data-id="${d.id}">
          <td class="muted num id-col">#${d.id}</td>
          <td>${UI.mealTag(d.type)}</td>
          <td class="food-col">${U.esc(summary)}${d.memo ? `<div class="small-note">${U.esc(d.memo)}</div>` : ''}</td>
          <td class="num">${U.num(a.sum.calories)}</td>
          <td class="num d-none d-md-table-cell">${U.num(a.sum.protein, 1)}</td>
          <td class="num"><span class="score-chip ${UI.scoreClass(a.score)}">${a.score}</span></td>
          <td class="num row-actions">
            <a class="btn btn-sm btn-quiet" href="diet-form.html?id=${d.id}">수정</a>
            <button type="button" class="btn btn-sm btn-quiet text-danger-ink del-btn" data-id="${d.id}">삭제</button>
          </td>
        </tr>`;
    }).join('');
  }

  body.addEventListener('click', async (e) => {
    const del = e.target.closest('.del-btn');
    if (del) {
      e.stopPropagation();
      const d = DietService.getDiet(del.dataset.id);
      const ok = await UI.confirm(`${U.prettyDate(d.date)} ${d.type} (#${d.id}) 기록을 삭제할까요?`, {
        title: '식단 삭제', okText: '삭제', danger: true,
      });
      if (!ok) return;
      DietService.deleteDiet(d.id);
      UI.toast(`#${d.id} 식단을 삭제했습니다.`);
      draw();
      return;
    }
    if (e.target.closest('a')) return;
    const row = e.target.closest('tr[data-id]');
    if (row) location.href = `diet-detail.html?id=${row.dataset.id}`;
  });

  filter.addEventListener('input', draw);
  filter.addEventListener('submit', (e) => e.preventDefault());
  U.$('#clearFilter').addEventListener('click', () => { filter.reset(); draw(); });

  // ID로 바로 찾기 (해시맵 단건 조회)
  U.$('#idForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const input = e.target.elements.dietId;
    const id = Number(input.value);
    if (!Number.isInteger(id) || id < 1) { UI.invalid(input, '1 이상의 숫자를 입력하세요.'); return; }
    const d = DietService.getDiet(id);
    if (!d || d.userId !== me.userId) { UI.invalid(input, `${id}번 식단을 찾을 수 없습니다.`); return; }
    location.href = `diet-detail.html?id=${id}`;
  });
  U.$('#idForm').addEventListener('input', (e) => UI.valid(e.target));

  draw();
});
