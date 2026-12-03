/* 챌린지 목록 + 만들기 (F312) — db/challenges.json */
boot(() => {
  const me = Layout.render('challenges');
  const listEl = U.$('#challengeList');
  let tab = U.param('tab') || 'all';

  function cover(ch) {
    if (ch.imageUrl) return `<img src="${U.esc(ch.imageUrl)}" alt="" loading="lazy">`;
    // 이미지가 없으면 종류별 색 + 목표 값으로 표지
    const color = { protein: '#3c6a46', calories: '#c2452b', carbs: '#b38524', fat: '#8a4b2b', meals: '#1d1f1b' }[ch.type] || '#1d1f1b';
    const t = ChallengeService.TYPES[ch.type];
    return `<div class="cover-goal" style="background:${color}">
      <span>${t ? t.label : ''}</span><b>${U.num(ch.goal)}<small>${t ? t.unit : ''}</small></b>
    </div>`;
  }

  function draw() {
    U.$$('#tabs [data-tab]').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
    let list = ChallengeService.list();
    if (tab === 'live') list = list.filter((c) => ChallengeService.status(c) === 'active');
    if (tab === 'mine') list = me ? list.filter((c) => ChallengeService.isJoined(c, me.userId)) : [];
    if (tab === 'done') list = list.filter((c) => ChallengeService.status(c) === 'ended');

    if (!list.length) {
      listEl.innerHTML = `<div class="col-12">${UI.empty(tab === 'mine' ? '참여 중인 챌린지가 없습니다.' : '해당하는 챌린지가 없습니다.')}</div>`;
      return;
    }
    listEl.innerHTML = list.map((ch) => {
      const st = ChallengeService.status(ch);
      const joined = me && ChallengeService.isJoined(ch, me.userId);
      const p = joined ? ChallengeService.progress(ch, me.userId) : null;
      return `
        <div class="col-sm-6 col-lg-4">
          <a class="ch-card" href="challenge.html?id=${ch.id}">
            <div class="ch-cover">${cover(ch)}<span class="tag solid ch-status st-${st}">${ChallengeService.STATUS_LABEL[st]}</span></div>
            <div class="ch-body">
              <h3>${U.esc(ch.title)}</h3>
              <p class="ch-goal">${ChallengeService.goalText(ch)}</p>
              <p class="ch-desc">${U.esc(ch.description)}</p>
              <div class="ch-meta">
                <span>${ch.startDate.slice(2).replace(/-/g, '.')} ~ ${ch.endDate.slice(5).replace('-', '.')}</span>
                <span>${U.num(ch.participants || 0)}명 참여</span>
              </div>
              ${p ? `<div class="meter mt-2"><span style="width:${p.pct}%"></span></div><div class="small-note mt-1">내 달성 ${p.done}/${p.total}${p.unit} (${p.pct}%)</div>` : ''}
            </div>
          </a>
        </div>`;
    }).join('');
  }

  U.$('#tabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-tab]');
    if (!b) return;
    if (b.dataset.tab === 'mine' && !me) { location.href = 'login.html?next=challenges.html'; return; }
    tab = b.dataset.tab;
    history.replaceState(null, '', `challenges.html?tab=${tab}`);
    draw();
  });

  // ---------- 만들기 ----------
  const newBtn = U.$('#newBtn');
  if (!me) {
    newBtn.textContent = '로그인하고 만들기';
    newBtn.removeAttribute('data-bs-toggle');
    newBtn.addEventListener('click', () => { location.href = 'login.html?next=challenges.html'; });
  }

  const form = U.$('#chForm');
  const preview = U.$('#imgPreview');
  let imageData = '';
  form.elements.startDate.value = U.today();
  form.elements.endDate.value = U.addDays(U.today(), 6);
  form.elements.type.innerHTML = Object.entries(ChallengeService.TYPES)
    .map(([k, t]) => `<option value="${k}">${t.label}</option>`).join('');

  const DEFAULT_GOAL = { protein: 100, calories: 2000, carbs: 150, fat: 50, meals: 21 };
  function syncGoal() {
    const t = ChallengeService.TYPES[form.elements.type.value];
    form.elements.goal.value = DEFAULT_GOAL[form.elements.type.value];
    U.$('#goalUnit').textContent = t.unit;
    U.$('#goalHint').textContent = ChallengeService.TYPES[form.elements.type.value].desc(form.elements.goal.value);
  }
  form.elements.type.addEventListener('change', syncGoal);
  form.elements.goal.addEventListener('input', () => {
    U.$('#goalHint').textContent = ChallengeService.TYPES[form.elements.type.value].desc(form.elements.goal.value || 0);
  });
  syncGoal();

  form.elements.image.addEventListener('change', async (e) => {
    const file = e.target.files[0];
    imageData = '';
    preview.innerHTML = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) { UI.invalid(e.target, '이미지 파일만 올릴 수 있습니다.'); e.target.value = ''; return; }
    if (file.size > 5 * 1024 * 1024) { UI.invalid(e.target, '5MB 이하 이미지를 골라주세요.'); e.target.value = ''; return; }
    UI.valid(e.target);
    imageData = await U.resizeImage(file, 480);
    preview.innerHTML = `<img src="${imageData}" alt="미리보기">`;
  });

  form.addEventListener('input', (e) => UI.valid(e.target));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const el = form.elements;
    const data = {
      title: el.title.value,
      description: el.description.value,
      type: el.type.value,
      goal: el.goal.value,
      startDate: el.startDate.value,
      endDate: el.endDate.value,
      imageUrl: imageData,
    };
    let result;
    try {
      result = ChallengeService.create(data, me.userId);
    } catch (err) {
      UI.toast('이미지가 커서 저장하지 못했습니다. 더 작은 이미지를 골라주세요.', 'error');
      return;
    }
    if (!result.ok) { UI.showErrors(form, result.errors); return; }
    bootstrap.Modal.getInstance('#chModal').hide();
    UI.flash('챌린지를 만들었습니다. 만든 사람은 자동으로 참여됩니다.');
    location.href = `challenge.html?id=${result.challenge.id}`;
  });

  draw();
});
