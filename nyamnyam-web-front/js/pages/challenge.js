/* 챌린지 상세: 참여 · 달성도 (F313), 삭제 (F312) — 달성도는 식단 기록으로 자동 계산 */
boot(() => {
  const me = Layout.render('challenges');
  const id = U.param('id');
  const root = U.$('#detail');

  function myRecord(ch, p) {
    const t = ChallengeService.TYPES[ch.type];
    if (!t) return '';
    if (t.rule === 'count') {
      const meals = DietService.getDiets(me.userId)
        .filter((d) => d.date >= ch.startDate && d.date <= ch.endDate)
        .sort((a, b) => a.date.localeCompare(b.date));
      return `
        <div class="d-flex align-items-end gap-3 mb-3">
          <div class="figure">${p.done}<span class="unit">/ ${ch.goal}끼</span></div>
          <div class="small-note pb-1">${p.pct}%</div>
        </div>
        <div class="meter mb-3"><span style="width:${p.pct}%"></span></div>
        ${meals.length ? `<ul class="line-list small">${meals.map((d) => `
          <li class="d-flex justify-content-between"><span>${U.prettyDate(d.date)} ${UI.mealTag(d.type)}</span>
          <a href="diet-detail.html?id=${d.id}">#${d.id}</a></li>`).join('')}</ul>`
          : '<p class="muted mb-0">기간 안에 기록한 식사가 없습니다.</p>'}`;
    }
    return `
      <div class="d-flex align-items-end gap-3 mb-3">
        <div class="figure">${p.pct}<span class="unit">%</span></div>
        <div class="small-note pb-1">목표 달성 ${p.done}일 / ${p.total}일</div>
      </div>
      <div class="check-grid">
        ${p.days.map((d) => `
          <div class="day ${d.ok ? 'on' : ''} ${d.recorded && !d.ok ? 'miss' : ''} ${d.future ? 'future' : ''} ${d.date === U.today() ? 'today' : ''}"
               title="${U.prettyDate(d.date)} · ${d.recorded ? `${U.num(d.value)}${t.unit}` : '기록 없음'}">
            <span class="d-num">${Number(d.date.slice(8))}</span>
            <span class="d-val">${d.recorded ? U.num(d.value) : '–'}</span>
          </div>`).join('')}
      </div>
      <p class="small-note mt-2 mb-0"><i class="legend on"></i>달성 <i class="legend miss"></i>기록했지만 미달 <i class="legend"></i>기록 없음 · 칸의 숫자는 그날 ${t.label}(${t.unit})</p>`;
  }

  function draw() {
    const ch = ChallengeService.get(id);
    if (!ch) {
      root.innerHTML = UI.empty('챌린지를 찾을 수 없습니다.', '<a class="btn btn-line" href="challenges.html">목록으로</a>');
      return;
    }
    const st = ChallengeService.status(ch);
    const owner = ch.ownerId ? UserService.getUser(ch.ownerId) : null;
    const joined = me && ChallengeService.isJoined(ch, me.userId);
    const isOwner = me && ch.ownerId === me.userId;
    const mine = joined ? ChallengeService.progress(ch, me.userId) : null;
    const t = ChallengeService.TYPES[ch.type];

    let action = '';
    if (!me) action = `<a class="btn btn-ink" href="login.html?next=${encodeURIComponent(`challenge.html?id=${ch.id}`)}">로그인하고 참여하기</a>`;
    else if (!joined && st !== 'ended') action = '<button class="btn btn-ink" id="joinBtn">참여하기</button>';
    else if (joined && !isOwner) action = '<button class="btn btn-quiet" id="leaveBtn">참여 취소</button>';
    if (isOwner) action += ' <button class="btn btn-danger-line" id="deleteBtn">챌린지 삭제</button>';

    const ranking = (ch.members || [])
      .map((uid) => ({ user: UserService.getUser(uid), ...ChallengeService.progress(ch, uid) }))
      .filter((r) => r.user)
      .sort((a, b) => b.pct - a.pct);

    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1>${U.esc(ch.title)}</h1>
          <p class="sub">${ChallengeService.STATUS_LABEL[st]} · ${U.prettyDate(ch.startDate, true)} ~ ${U.prettyDate(ch.endDate)}${owner ? ` · 만든 사람 ${U.esc(owner.name)}` : ''}</p>
        </div>
        <div class="actions">${action}</div>
      </div>
      <div class="row g-4">
        <div class="col-lg-7">
          ${ch.imageUrl ? `<img class="ch-hero" src="${U.esc(ch.imageUrl)}" alt="${U.esc(ch.title)} 대표 이미지">` : ''}
          <div class="sheet">
            <div class="sheet-title">목표</div>
            <dl class="ch-spec">
              <div><dt>종류</dt><dd>${t ? t.label : U.esc(ch.type)}</dd></div>
              <div><dt>목표</dt><dd>${ChallengeService.goalText(ch)}</dd></div>
              <div><dt>참여</dt><dd>${U.num(ch.participants || 0)}명</dd></div>
            </dl>
            <p class="pre-line mb-0 mt-3">${U.esc(ch.description)}</p>
          </div>
          ${joined ? `
          <div class="sheet">
            <div class="sheet-title">내 달성도 <small>식단 기록으로 자동 계산</small></div>
            ${myRecord(ch, mine)}
          </div>` : (me && st !== 'ended' ? '<div class="callout">참여하면 식단 기록을 바탕으로 달성도가 자동으로 계산됩니다.</div>' : '')}
        </div>
        <div class="col-lg-5">
          <div class="sheet">
            <div class="sheet-title">이 사이트에서 참여한 회원 <small>${ranking.length}명</small></div>
            ${ranking.length ? `<ol class="rank-list">
              ${ranking.map((r) => `
                <li class="${me && r.user.userId === me.userId ? 'me' : ''}">
                  <span class="who">${U.esc(r.user.name)}</span>
                  <span class="meter"><span style="width:${r.pct}%"></span></span>
                  <span class="num small-note">${r.pct}%</span>
                </li>`).join('')}
            </ol>` : '<p class="muted mb-0">아직 없습니다. 첫 참여자가 되어 보세요.</p>'}
            <p class="small-note mt-3 mb-0">전체 참여자 수(${U.num(ch.participants || 0)}명)는 챌린지 파일의 값입니다.</p>
          </div>
        </div>
      </div>`;

    bind(ch);
  }

  function bind(ch) {
    const join = U.$('#joinBtn');
    if (join) join.addEventListener('click', () => {
      ChallengeService.join(ch.id, me.userId);
      UI.toast('챌린지에 참여했습니다.');
      draw();
    });
    const leave = U.$('#leaveBtn');
    if (leave) leave.addEventListener('click', async () => {
      if (!(await UI.confirm('참여를 취소할까요?', { okText: '참여 취소', danger: true }))) return;
      ChallengeService.leave(ch.id, me.userId);
      UI.toast('참여를 취소했습니다.');
      draw();
    });
    const del = U.$('#deleteBtn');
    if (del) del.addEventListener('click', async () => {
      if (!(await UI.confirm(`"${ch.title}" 챌린지를 삭제할까요?`, { title: '챌린지 삭제', okText: '삭제', danger: true }))) return;
      ChallengeService.remove(ch.id, me.userId);
      UI.flash('챌린지를 삭제했습니다.');
      location.href = 'challenges.html';
    });
  }

  draw();
});
