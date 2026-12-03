/* 내 정보: 조회(F307) · 수정(F308) · 탈퇴(F309) · 음식 데이터 관리 */
boot(() => {
  Layout.render('mypage');
  const me = Layout.requireLogin();
  if (!me) return;

  const goal = UserService.GOALS;

  function drawSummary() {
    const u = UserService.getUser(me.userId);
    const t = UserService.targets(u);
    const bmi = UserService.bmi(u);
    const bmiText = bmi < 18.5 ? '저체중' : bmi < 23 ? '정상' : bmi < 25 ? '과체중' : '비만';

    U.$('#profileName').textContent = u.name;
    U.$('#profileMeta').innerHTML = `${U.esc(u.userId)} · ${U.stamp(u.regDate).slice(0, 10)} 가입${u.role === 'expert' ? ' · <span class="tag leaf">전문가</span>' : ''}`;
    U.$('#followCount').innerHTML = `
      <a href="people.html?tab=following">팔로잉 <b>${UserService.following(u.userId).length}</b></a>
      <a href="people.html?tab=followers">팔로워 <b>${UserService.followers(u.userId).length}</b></a>
      <span>기록한 식사 <b>${DietService.getDiets(u.userId).length}</b></span>`;

    U.$('#bodyNumbers').innerHTML = `
      <div class="spec"><span>키 / 몸무게</span><b>${u.height}cm · ${u.weight}kg</b></div>
      <div class="spec"><span>BMI</span><b>${bmi} <small>${bmiText}</small></b></div>
      <div class="spec"><span>기초대사량</span><b>${U.num(t.bmr)} kcal</b></div>
      <div class="spec"><span>하루 권장</span><b>${U.num(t.kcal)} kcal</b></div>
      <div class="spec wide"><span>목표 · ${goal[u.goal].label}</span>
        <b><i class="dot c"></i>탄 ${t.grams.c}g <i class="dot p"></i>단 ${t.grams.p}g <i class="dot f"></i>지 ${t.grams.f}g</b></div>
      <div class="spec wide"><span>건강 정보</span><b>흡연 ${u.smoking === 'y' ? '함' : '안 함'} · 음주 ${u.drinking === 'y' ? '함' : '안 함'} · 질환 ${u.diseaseList.length ? u.diseaseList.map(U.esc).join(', ') : '없음'}</b></div>`;
  }

  // ---- 수정 폼 ----
  const form = U.$('#profileForm');
  form.insertAdjacentHTML('afterbegin', ProfileForm.html({ signup: false }));
  const diseases = ProfileForm.bind(form);

  function fillForm() {
    const u = UserService.getUser(me.userId);
    ProfileForm.fill(form, u);
    diseases.set(u.diseaseList);
    form.elements.password.value = '';
    form.elements.password2.value = '';
    UI.clearErrors(form);
  }

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = ProfileForm.read(form);
    const patch = { ...data, diseaseList: diseases.get() };
    delete patch.userId;
    delete patch.password2;

    const errors = {};
    if (data.password || data.password2) {
      if (data.password !== data.password2) errors.password2 = '비밀번호가 서로 다릅니다.';
    }
    const result = Object.keys(errors).length ? { ok: false, errors } : UserService.update(me.userId, patch);
    if (!result.ok) {
      UI.showErrors(form, result.errors);
      ProfileForm.markSegErrors(form, result.errors);
      return;
    }
    UI.toast('회원 정보를 저장했습니다.');
    drawSummary();
    fillForm();
    U.$('#site-header .nav-user strong').textContent = result.user.name;
  });
  U.$('#resetForm').addEventListener('click', fillForm);

  // ---- 탈퇴 ----
  U.$('#withdrawForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const pw = e.target.elements.confirmPw;
    if (pw.value !== UserService.getUser(me.userId).password) {
      UI.invalid(pw, '비밀번호가 맞지 않습니다.');
      return;
    }
    UI.valid(pw);
    const ok = await UI.confirm('탈퇴하면 이 계정으로 다시 로그인할 수 없습니다.\n기록한 식단도 함께 지워집니다.', {
      title: '정말 탈퇴할까요?', okText: '탈퇴하기', danger: true,
    });
    if (!ok) return;
    DietService.deleteByUser(me.userId);
    UserService.remove(me.userId);
    UI.flash('탈퇴가 완료되었습니다. 그동안 이용해 주셔서 감사합니다.');
    location.href = 'index.html';
  });

  // ---- 데이터 파일 (db/*.json) ----
  const FILE_DESC = {
    'nn.users': '회원', 'nn.diets': '식단 (meals)', 'nn.posts': '게시판 (posts·comments)', 'nn.challenges': '챌린지',
  };

  function drawFiles() {
    const st = DB.status();
    const pending = DB.dirty();
    U.$('#fileState').innerHTML = {
      file: `<b class="good">${U.esc(DB.folderName())}</b> 폴더에 연결됨 · 등록·수정·삭제할 때마다 JSON 파일에 바로 저장합니다.`,
      permission: '전에 연결한 폴더가 있습니다. 브라우저를 다시 열면 쓰기 권한을 한 번 더 확인해야 합니다.',
      local: 'db 폴더의 JSON 파일을 읽어 왔습니다. 바꾼 내용을 파일에 저장하려면 <b>db 폴더를 연결</b>하세요. (Chrome·Edge)',
      unsupported: '이 브라우저는 폴더에 직접 저장할 수 없습니다. 바꾼 내용은 JSON 파일로 내려받아 db 폴더에 덮어쓰세요.',
    }[st];

    const rows = Object.entries(DB.TABLES).map(([key, t]) => `
      <tr>
        <td><code>${t.file}</code></td>
        <td>${FILE_DESC[key]}</td>
        <td class="num">${Object.keys(Store.read(key, {})).length}${pending.includes(key) ? ' <span class="tag warn">미저장</span>' : ''}</td>
      </tr>`);
    rows.push(`<tr><td><code>foods.json</code></td><td>음식 DB</td><td class="num">${U.num(FoodService.all().length)}</td></tr>`);
    const st2 = DB.getStats();
    rows.push(`<tr><td><code>health-stats.json</code></td><td>2023 국민건강통계</td><td class="num">${st2 ? '읽기 전용' : '<span class="tag warn">없음</span>'}</td></tr>`);
    U.$('#fileRows').innerHTML = rows.join('');

    const connectLabel = { file: '', permission: '폴더 다시 연결', local: 'db 폴더 연결', unsupported: '' }[st];
    U.$('#fileActions').innerHTML = `
      ${connectLabel ? `<button type="button" class="btn btn-ink btn-sm" id="connectBtn">${connectLabel}</button>` : ''}
      <button type="button" class="btn btn-line btn-sm" id="downloadBtn">JSON 내려받기</button>
      <button type="button" class="btn btn-quiet btn-sm" id="reloadBtn">파일에서 다시 불러오기</button>
      ${st === 'file' ? '<button type="button" class="btn btn-quiet btn-sm" id="disconnectBtn">연결 해제</button>' : ''}`;

    const c = U.$('#connectBtn');
    if (c) c.addEventListener('click', Layout.connectFromUi);
    U.$('#downloadBtn').addEventListener('click', async () => {
      const names = await DB.downloadAll();
      UI.toast(`${names.length}개 파일을 내려받았습니다. 프로젝트의 db 폴더에 덮어쓰세요.`);
    });
    U.$('#reloadBtn').addEventListener('click', async () => {
      const msg = DB.dirty().length
        ? '아직 JSON 파일에 저장하지 않은 변경 내용이 사라집니다.\n파일 내용으로 다시 불러올까요?'
        : 'db 폴더의 JSON 파일을 다시 읽어 옵니다.';
      if (!(await UI.confirm(msg, { title: '다시 불러오기', okText: '불러오기', danger: DB.dirty().length > 0 }))) return;
      try {
        await DB.reload();
        UI.flash('JSON 파일에서 다시 불러왔습니다.');
        location.href = UserService.current() ? 'mypage.html' : 'login.html';
      } catch (err) {
        UI.toast(err.message, 'error');
      }
    });
    const d = U.$('#disconnectBtn');
    if (d) d.addEventListener('click', async () => {
      await DB.disconnect();
      UI.toast('폴더 연결을 해제했습니다. 이제 바꾼 내용은 브라우저에만 남습니다.');
    });
  }
  DB.onChange(drawFiles);

  U.$('#foodFile').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const btnLabel = U.$('#foodFileLabel');
    btnLabel.textContent = '읽는 중…';
    try {
      const buf = await file.arrayBuffer();
      // 공공데이터 CSV는 EUC-KR인 경우가 많아서 먼저 UTF-8로 읽고, 깨지면 EUC-KR로 다시 읽는다
      let text = new TextDecoder('utf-8').decode(buf);
      if (text.includes('�')) text = new TextDecoder('euc-kr').decode(buf);
      const { count, where } = await FoodService.importCsv(text);
      UI.toast(where === 'file'
        ? `음식 ${U.num(count)}건을 foods.json에 저장했습니다.`
        : `음식 ${U.num(count)}건을 불러왔습니다. 폴더를 연결하거나 내려받아야 foods.json에 남습니다.`);
    } catch (err) {
      const msg = err && err.name === 'QuotaExceededError'
        ? '파일이 커서 브라우저에 임시 보관할 수 없습니다. db 폴더를 먼저 연결한 뒤 다시 불러오세요.'
        : (err.message || '파일을 읽지 못했습니다.');
      UI.toast(msg, 'error');
    } finally {
      btnLabel.textContent = '음식 DB(CSV) 불러오기';
      e.target.value = '';
      drawFiles();
    }
  });

  drawSummary();
  fillForm();
  drawFiles();
  if (location.hash === '#dataFiles') U.$('#dataFiles').scrollIntoView();
});
