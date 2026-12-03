/* 식단 작성 (F301) · 수정 (F303) */
boot(() => {
  Layout.render('diets');
  const me = Layout.requireLogin();
  if (!me) return;

  const editId = U.param('id');
  let editing = null;
  if (editId) {
    editing = DietService.getDiet(editId);
    if (!editing || editing.userId !== me.userId) {
      UI.flash(`${editId}번 식단을 찾을 수 없습니다.`, 'error');
      location.replace('diets.html');
      return;
    }
  }

  const form = U.$('#dietForm');
  const rowsEl = U.$('#foodRows');
  const searchInput = U.$('#foodSearch');
  const suggestEl = U.$('#suggest');
  let foods = [];

  // ---------- 초기값 ----------
  form.elements.date.max = U.today();
  if (editing) {
    U.$('#formTitle').textContent = `식단 수정 #${editing.id}`;
    U.$('#formSub').textContent = `${U.prettyDate(editing.date)} ${editing.type}에 기록한 내용을 고칩니다.`;
    U.$('#submitBtn').textContent = '수정 저장';
    U.$('#cancelLink').href = `diet-detail.html?id=${editing.id}`;
    form.elements.date.value = editing.date;
    form.querySelector(`input[name="type"][value="${editing.type}"]`).checked = true;
    form.elements.memo.value = editing.memo || '';
    foods = editing.foods.map((f) => ({ ...f }));
  } else {
    form.elements.date.value = U.param('date') && U.param('date') <= U.today() ? U.param('date') : U.today();
    const type = U.param('type') || guessMeal();
    const r = form.querySelector(`input[name="type"][value="${type}"]`);
    if (r) r.checked = true;
  }

  function guessMeal() {
    const h = new Date().getHours();
    if (h < 10) return '아침';
    if (h < 15) return '점심';
    if (h < 21) return '저녁';
    return '간식';
  }

  // ---------- 음식 목록 ----------
  function drawRows() {
    if (!foods.length) {
      rowsEl.innerHTML = '<tr class="no-food"><td colspan="6">위에서 음식을 검색해 추가하세요.</td></tr>';
    } else {
      rowsEl.innerHTML = foods.map((f, i) => `
        <tr>
          <td class="food-name">${U.esc(FoodService.label(f))}<div class="small-note">1인분${f.weight ? ` ${f.weight}g` : ''} · ${U.num(f.calories)}kcal</div></td>
          <td class="amount-col">
            <div class="stepper">
              <button type="button" class="step" data-i="${i}" data-d="-0.5" aria-label="${U.esc(f.name)} 줄이기">−</button>
              <input type="number" class="amount" data-i="${i}" value="${f.amount}" min="0.5" max="10" step="0.5" aria-label="${U.esc(f.name)} 인분">
              <button type="button" class="step" data-i="${i}" data-d="0.5" aria-label="${U.esc(f.name)} 늘리기">+</button>
            </div>
          </td>
          <td class="num">${U.num(f.calories * f.amount)}</td>
          <td class="num d-none d-sm-table-cell">${U.num(f.protein * f.amount, 1)}</td>
          <td class="num d-none d-sm-table-cell">${U.num(f.carbs * f.amount, 1)} / ${U.num(f.fat * f.amount, 1)}</td>
          <td class="num"><button type="button" class="btn-x" data-remove="${i}" aria-label="${U.esc(f.name)} 빼기">×</button></td>
        </tr>`).join('');
    }
    const s = DietService.totals(foods);
    U.$('#foodTotals').innerHTML = `
      <td>합계 <span class="small-note">${foods.length}가지</span></td><td></td>
      <td class="num">${U.num(s.calories)}</td>
      <td class="num d-none d-sm-table-cell">${U.num(s.protein, 1)}</td>
      <td class="num d-none d-sm-table-cell">${U.num(s.carbs, 1)} / ${U.num(s.fat, 1)}</td><td></td>`;
    drawPreview();
  }

  function addFood(f) {
    const same = foods.find((x) => x.name === f.name);
    if (same) {
      same.amount = Math.min(10, same.amount + 1);
      UI.toast(`${FoodService.label(f)} 양을 ${same.amount}인분으로 늘렸습니다.`);
    } else {
      const item = { name: f.name, calories: f.calories, protein: f.protein, carbs: f.carbs, fat: f.fat, amount: 1 };
      if (f.sodium !== undefined) item.sodium = f.sodium;
      if (f.sugar !== undefined) item.sugar = f.sugar;
      if (f.weight) item.weight = f.weight;
      foods.push(item);
    }
    clearFoodError();
    drawRows();
  }

  rowsEl.addEventListener('click', (e) => {
    const rm = e.target.closest('[data-remove]');
    if (rm) { foods.splice(Number(rm.dataset.remove), 1); drawRows(); return; }
    const st = e.target.closest('.step');
    if (st) {
      const f = foods[Number(st.dataset.i)];
      f.amount = Math.min(10, Math.max(0.5, f.amount + Number(st.dataset.d)));
      drawRows();
    }
  });
  rowsEl.addEventListener('change', (e) => {
    if (!e.target.classList.contains('amount')) return;
    const f = foods[Number(e.target.dataset.i)];
    let v = Math.round(Number(e.target.value) * 2) / 2;
    if (!(v >= 0.5)) v = 0.5;
    f.amount = Math.min(10, v);
    drawRows();
  });

  // ---------- 검색 자동완성 ----------
  let results = [];
  let cursor = -1;

  function drawSuggest() {
    const q = searchInput.value.trim();
    if (!q) { suggestEl.hidden = true; return; }
    results = FoodService.search(q, 8);
    cursor = results.length ? 0 : -1;
    suggestEl.innerHTML = results.length
      ? results.map((f, i) => `
        <button type="button" data-i="${i}" class="${i === cursor ? 'on' : ''}" role="option">
          <span>${U.esc(FoodService.label(f))}${f.maker ? ` <small class="muted">${U.esc(f.maker)}</small>` : ''}${f.partial ? ' <small class="partial">일부 성분 없음</small>' : ''}</span>
          <span class="meta">1인분 ${f.weight}${f.unit} · ${U.num(f.calories)}kcal · 단 ${U.num(f.protein, 1)}g</span>
        </button>`).join('')
      : `<div class="none">"${U.esc(q)}"에 맞는 음식이 없습니다. <button type="button" class="btn-link-plain" id="openManual">직접 입력하기</button></div>`;
    suggestEl.hidden = false;
  }
  function moveCursor(step) {
    if (!results.length) return;
    cursor = (cursor + step + results.length) % results.length;
    U.$$('button[data-i]', suggestEl).forEach((b, i) => b.classList.toggle('on', i === cursor));
    const on = suggestEl.querySelector('.on');
    if (on) on.scrollIntoView({ block: 'nearest' });
  }
  function pick(i) {
    addFood(results[i]);
    searchInput.value = '';
    suggestEl.hidden = true;
    searchInput.focus();
  }

  searchInput.addEventListener('input', drawSuggest);
  searchInput.addEventListener('focus', drawSuggest);
  searchInput.addEventListener('keydown', (e) => {
    if (e.isComposing) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); moveCursor(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); moveCursor(-1); }
    else if (e.key === 'Enter') { e.preventDefault(); if (cursor >= 0 && !suggestEl.hidden) pick(cursor); }
    else if (e.key === 'Escape') { suggestEl.hidden = true; }
  });
  suggestEl.addEventListener('mousedown', (e) => e.preventDefault()); // blur 전에 클릭 처리
  suggestEl.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-i]');
    if (b) pick(Number(b.dataset.i));
    if (e.target.id === 'openManual') {
      manual.elements.mName.value = searchInput.value.trim();
      suggestEl.hidden = true;
      bootstrap.Collapse.getOrCreateInstance('#manualBox').show();
      manual.elements.mKcal.focus();
    }
  });
  searchInput.addEventListener('blur', () => setTimeout(() => { suggestEl.hidden = true; }, 120));

  // ---------- 직접 입력 ----------
  const manual = U.$('#manualForm');
  U.$('#manualAdd').addEventListener('click', () => {
    const el = manual.elements;
    const errors = {};
    const name = el.mName.value.trim();
    if (!name) errors.mName = '음식 이름을 입력하세요.';
    const nums = {};
    [['mKcal', '칼로리'], ['mPro', '단백질'], ['mCarb', '탄수화물'], ['mFat', '지방']].forEach(([k, label]) => {
      const raw = el[k].value.trim();
      const v = Number(raw);
      if (raw === '' || !(v >= 0)) errors[k] = `${label}은 0 이상 숫자`;
      else if (v > 5000) errors[k] = '값이 너무 큽니다';
      nums[k] = v;
    });
    U.$$('input', manual).forEach((i) => UI.valid(i));
    Object.entries(errors).forEach(([k, m]) => UI.invalid(el[k], m));
    if (Object.keys(errors).length) return;

    addFood({ name, calories: nums.mKcal, protein: nums.mPro, carbs: nums.mCarb, fat: nums.mFat });
    U.$$('input', manual).forEach((i) => { i.value = ''; });
    el.mName.focus();
  });
  manual.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); U.$('#manualAdd').click(); }
  });

  // ---------- 미리 보는 분석 ----------
  function drawPreview() {
    const box = U.$('#preview');
    const type = (form.querySelector('input[name="type"]:checked') || {}).value || '점심';
    if (!foods.length) {
      box.innerHTML = '<p class="muted mb-0">음식을 넣으면 이 끼니의 점수를 바로 계산해 보여드립니다.</p>';
      return;
    }
    const a = DietService.analyze(foods, type, me);
    box.innerHTML = `
      <div class="preview-top">
        <div class="stamp sm ${UI.scoreClass(a.score)}"><b>${a.score}</b><span>점</span></div>
        <div>
          <div class="fw-bold">${a.grade}</div>
          <div class="small-note">${type} 기준 ${U.num(a.mealKcal)}kcal 중 ${U.num(a.sum.calories)}kcal</div>
        </div>
      </div>
      <div class="ratio-bar" title="탄·단·지 비율">
        <span class="c" style="width:${a.ratio.c}%"></span><span class="p" style="width:${a.ratio.p}%"></span><span class="f" style="width:${a.ratio.f}%"></span>
      </div>
      <div class="small-note ratio-legend"><span><i class="dot c"></i>탄 ${Math.round(a.ratio.c)}%</span><span><i class="dot p"></i>단 ${Math.round(a.ratio.p)}%</span><span><i class="dot f"></i>지 ${Math.round(a.ratio.f)}%</span></div>
      <ul class="note-list">${a.notes.map((n) => `<li>${U.esc(n)}</li>`).join('')}</ul>`;
  }
  form.addEventListener('change', (e) => { if (e.target.name === 'type') { drawPreview(); clearSeg(); } });

  // ---------- 저장 ----------
  function clearFoodError() { U.$('#foodError').hidden = true; U.$('#foodBox').classList.remove('has-error'); }
  function clearSeg() { U.$('#typeSeg').classList.remove('is-invalid'); U.$('#typeError').hidden = true; }

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = {
      id: editing ? editing.id : undefined,
      userId: me.userId,
      date: form.elements.date.value,
      type: (form.querySelector('input[name="type"]:checked') || {}).value,
      memo: form.elements.memo.value,
      foods,
    };
    const result = editing ? DietService.updateDiet(data) : DietService.add(data);
    if (!result.ok) {
      const err = result.errors;
      UI.clearErrors(form);
      if (err.date) UI.invalid(form.elements.date, err.date);
      if (err.memo) UI.invalid(form.elements.memo, err.memo);
      if (err.type) { U.$('#typeSeg').classList.add('is-invalid'); U.$('#typeError').textContent = err.type; U.$('#typeError').hidden = false; }
      if (err.foods) {
        U.$('#foodError').textContent = err.foods;
        U.$('#foodError').hidden = false;
        U.$('#foodBox').classList.add('has-error');
        searchInput.focus();
      }
      return;
    }
    UI.flash(editing ? `#${result.diet.id} 식단을 수정했습니다.` : `식단을 기록했습니다. (#${result.diet.id})`);
    location.href = `diet-detail.html?id=${result.diet.id}`;
  });

  form.elements.date.addEventListener('input', () => UI.valid(form.elements.date));
  drawRows();
});
