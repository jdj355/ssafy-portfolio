/* 게시글 쓰기 · 수정 (F314) — db/community.json */
boot(() => {
  Layout.render('board');
  const me = Layout.requireLogin();
  if (!me) return;

  const form = U.$('#postForm');
  const editId = U.param('id');
  let editing = null;
  if (editId) {
    editing = BoardService.getPost(editId);
    if (!BoardService.isOwner(editing, me)) {
      UI.flash('수정할 수 없는 글입니다.', 'error');
      location.replace('board.html');
      return;
    }
  }

  // 게시판(category) 선택
  form.elements.category.innerHTML = Object.entries(BoardService.BOARDS)
    .map(([k, label]) => `<option value="${U.esc(k)}">${label}</option>`).join('');

  // '식단' 게시판일 때 내 식단 첨부
  const myDiets = DietService.getDiets(me.userId);
  form.elements.dietId.innerHTML = '<option value="">첨부하지 않음</option>' + myDiets.map((d) => {
    const s = DietService.totals(d.foods);
    const names = d.foods.map((f) => FoodService.label(f));
    return `<option value="${d.id}">#${d.id} ${d.date} ${d.type} · ${U.esc(names.slice(0, 2).join(', '))}${names.length > 2 ? ' 외' : ''} (${Math.round(s.calories)}kcal)</option>`;
  }).join('');

  function toggleDiet() {
    U.$('#dietField').hidden = form.elements.category.value !== '식단';
  }

  if (editing) {
    U.$('#formTitle').textContent = '글 수정';
    U.$('#submitBtn').textContent = '수정 저장';
    U.$('#cancelLink').href = `post.html?id=${editing.id}`;
    form.elements.category.value = editing.category;
    form.elements.title.value = editing.title;
    form.elements.content.value = editing.content;
    form.elements.dietId.value = editing.dietId || '';
  } else {
    const b = U.param('board');
    form.elements.category.value = b && BoardService.BOARDS[b] ? b : '자유';
    const dietId = U.param('dietId');
    if (dietId && myDiets.some((d) => String(d.id) === dietId)) {
      form.elements.category.value = '식단';
      form.elements.dietId.value = dietId;
      const d = DietService.getDiet(dietId);
      form.elements.title.value = `${d.type} 식단 공유합니다`;
    }
    U.$('#cancelLink').href = `board.html?board=${encodeURIComponent(form.elements.category.value)}`;
  }
  toggleDiet();

  const counter = U.$('#contentCount');
  const updateCount = () => { counter.textContent = `${form.elements.content.value.length}자`; };
  updateCount();

  form.elements.category.addEventListener('change', toggleDiet);
  form.addEventListener('input', (e) => { UI.valid(e.target); if (e.target.name === 'content') updateCount(); });

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = {
      category: form.elements.category.value,
      title: form.elements.title.value,
      content: form.elements.content.value,
      dietId: form.elements.category.value === '식단' ? form.elements.dietId.value : null,
    };
    const r = editing ? BoardService.updatePost(editing.id, data, me) : BoardService.createPost(data, me);
    if (!r.ok) { UI.showErrors(form, r.errors); return; }
    UI.flash(editing ? '글을 수정했습니다.' : '글을 등록했습니다.');
    location.href = `post.html?id=${r.post.id}`;
  });
});
