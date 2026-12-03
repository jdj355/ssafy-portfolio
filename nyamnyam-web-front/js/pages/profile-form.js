/**
 * 회원가입과 내 정보 수정에서 같이 쓰는 입력 칸
 * (UserTest.java 의 userAdd / userUpdate 입력 항목을 웹 폼으로 옮김)
 */
const ProfileForm = (() => {
  function seg(name, options, required = true) {
    return `<div class="seg" role="radiogroup">
      ${options.map(([v, label], i) => `
        <input type="radio" name="${name}" id="${name}-${v}" value="${v}" ${required && i === 0 ? '' : ''}>
        <label for="${name}-${v}">${label}</label>`).join('')}
    </div>`;
  }

  function html({ signup }) {
    const account = signup ? `
      <fieldset class="form-block">
        <legend>계정</legend>
        <div class="field">
          <label class="form-label" for="userId">아이디<span class="req">*</span></label>
          <div class="input-group">
            <input class="form-control" id="userId" name="userId" autocomplete="username" maxlength="12" placeholder="영문, 숫자 4~12자">
            <button class="btn btn-line" type="button" id="checkIdBtn">중복 확인</button>
          </div>
          <div class="form-text" id="idHint"></div>
        </div>
        <div class="row g-3">
          <div class="col-sm-6 field">
            <label class="form-label" for="password">비밀번호<span class="req">*</span></label>
            <input class="form-control" type="password" id="password" name="password" autocomplete="new-password" placeholder="영문+숫자 6~20자">
          </div>
          <div class="col-sm-6 field">
            <label class="form-label" for="password2">비밀번호 확인<span class="req">*</span></label>
            <input class="form-control" type="password" id="password2" name="password2" autocomplete="new-password">
          </div>
        </div>
      </fieldset>` : `
      <fieldset class="form-block">
        <legend>비밀번호 변경 <span class="legend-note">바꿀 때만 입력하세요</span></legend>
        <div class="row g-3">
          <div class="col-sm-6 field">
            <label class="form-label" for="password">새 비밀번호</label>
            <input class="form-control" type="password" id="password" name="password" autocomplete="new-password" placeholder="영문+숫자 6~20자">
          </div>
          <div class="col-sm-6 field">
            <label class="form-label" for="password2">새 비밀번호 확인</label>
            <input class="form-control" type="password" id="password2" name="password2" autocomplete="new-password">
          </div>
        </div>
      </fieldset>`;

    const activity = Object.entries(UserService.ACTIVITY)
      .map(([v, l]) => `<option value="${v}">${l}</option>`).join('');
    const goals = Object.entries(UserService.GOALS)
      .map(([v, g]) => `<option value="${v}">${g.label}</option>`).join('');

    return `
      ${account}
      <fieldset class="form-block">
        <legend>기본 정보</legend>
        <div class="row g-3">
          <div class="col-sm-6 field">
            <label class="form-label" for="name">이름<span class="req">*</span></label>
            <input class="form-control" id="name" name="name" maxlength="20" autocomplete="name">
          </div>
          <div class="col-sm-6 field">
            <span class="form-label d-block">성별<span class="req">*</span></span>
            ${seg('gender', [['M', '남성'], ['F', '여성']])}
          </div>
        </div>
        <div class="row g-3">
          <div class="col-4 field">
            <label class="form-label" for="age">나이<span class="req">*</span></label>
            <div class="input-group"><input class="form-control" type="number" id="age" name="age" min="1" max="120" inputmode="numeric"><span class="input-group-text">세</span></div>
          </div>
          <div class="col-4 field">
            <label class="form-label" for="height">키<span class="req">*</span></label>
            <div class="input-group"><input class="form-control" type="number" id="height" name="height" min="100" max="230" step="0.1" inputmode="decimal"><span class="input-group-text">cm</span></div>
          </div>
          <div class="col-4 field">
            <label class="form-label" for="weight">몸무게<span class="req">*</span></label>
            <div class="input-group"><input class="form-control" type="number" id="weight" name="weight" min="20" max="250" step="0.1" inputmode="decimal"><span class="input-group-text">kg</span></div>
          </div>
        </div>
      </fieldset>

      <fieldset class="form-block">
        <legend>건강 목표</legend>
        <div class="row g-3">
          <div class="col-sm-6 field">
            <label class="form-label" for="goal">목표</label>
            <select class="form-select" id="goal" name="goal">${goals}</select>
          </div>
          <div class="col-sm-6 field">
            <label class="form-label" for="activity">평소 활동량</label>
            <select class="form-select" id="activity" name="activity">${activity}</select>
          </div>
        </div>
        <div class="row g-3">
          <div class="col-6 field">
            <span class="form-label d-block">흡연</span>
            ${seg('smoking', [['n', '안 함'], ['y', '함']])}
          </div>
          <div class="col-6 field">
            <span class="form-label d-block">음주</span>
            ${seg('drinking', [['n', '안 함'], ['y', '함']])}
          </div>
        </div>
        <div class="field">
          <label class="form-label" for="diseaseInput">관리 중인 질환</label>
          <input class="form-control" id="diseaseInput" placeholder="예: 고혈압 입력 후 Enter" maxlength="20">
          <div class="chips" id="diseaseChips"></div>
          <div class="form-text">입력한 질환은 식단 분석과 운동 추천에 반영됩니다.</div>
        </div>
      </fieldset>

      <fieldset class="form-block">
        <legend>연락처 <span class="legend-note">선택</span></legend>
        <div class="row g-3">
          <div class="col-sm-6 field">
            <label class="form-label" for="phoneNumber">휴대폰</label>
            <input class="form-control" id="phoneNumber" name="phoneNumber" placeholder="010-1234-5678" inputmode="tel" autocomplete="tel">
          </div>
          <div class="col-sm-6 field">
            <label class="form-label" for="email">이메일</label>
            <input class="form-control" id="email" name="email" type="email" autocomplete="email">
          </div>
        </div>
        <div class="field">
          <label class="form-label" for="address">주소</label>
          <input class="form-control" id="address" name="address" autocomplete="street-address">
        </div>
      </fieldset>`;
  }

  /** 질환 칩 입력 연결 */
  function bind(form) {
    let diseases = [];
    const input = form.querySelector('#diseaseInput');
    const box = form.querySelector('#diseaseChips');

    function draw() {
      box.innerHTML = diseases.map((d, i) => `
        <span class="chip">${U.esc(d)}<button type="button" data-i="${i}" aria-label="${U.esc(d)} 삭제">×</button></span>`).join('');
    }
    function addFromInput() {
      const v = input.value.trim();
      if (!v) return;
      if (!diseases.includes(v)) {
        if (diseases.length >= 8) { UI.toast('질환은 8개까지 넣을 수 있습니다.'); return; }
        diseases.push(v);
      }
      input.value = '';
      draw();
    }
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); addFromInput(); }
    });
    input.addEventListener('blur', addFromInput);
    box.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-i]');
      if (!b) return;
      diseases.splice(Number(b.dataset.i), 1);
      draw();
    });

    // 입력하면 해당 칸의 오류 표시 지우기
    form.addEventListener('input', (e) => { if (e.target.classList.contains('is-invalid')) UI.valid(e.target); });
    form.addEventListener('change', (e) => {
      if (e.target.type === 'radio') {
        const s = e.target.closest('.seg');
        s.classList.remove('is-invalid');
        const fb = s.parentElement.querySelector('.invalid-feedback');
        if (fb) fb.style.display = 'none';
      }
    });

    return {
      get: () => diseases.slice(),
      set: (list) => { diseases = (list || []).slice(); draw(); },
    };
  }

  function fill(form, u) {
    ['name', 'age', 'height', 'weight', 'phoneNumber', 'email', 'address', 'goal', 'activity'].forEach((k) => {
      if (form.elements[k]) form.elements[k].value = u[k] ?? '';
    });
    ['gender', 'smoking', 'drinking'].forEach((k) => {
      const r = form.querySelector(`input[name="${k}"][value="${u[k]}"]`);
      if (r) r.checked = true;
    });
  }

  function read(form) {
    const v = (k) => (form.elements[k] ? form.elements[k].value.trim() : '');
    const radio = (k) => (form.querySelector(`input[name="${k}"]:checked`) || {}).value || '';
    return {
      userId: v('userId'),
      password: form.elements.password ? form.elements.password.value : '',
      password2: form.elements.password2 ? form.elements.password2.value : '',
      name: v('name'),
      gender: radio('gender'),
      age: v('age') === '' ? NaN : Number(v('age')),
      height: v('height') === '' ? NaN : Number(v('height')),
      weight: v('weight') === '' ? NaN : Number(v('weight')),
      goal: v('goal'),
      activity: v('activity'),
      smoking: radio('smoking') || 'n',
      drinking: radio('drinking') || 'n',
      phoneNumber: v('phoneNumber'),
      email: v('email'),
      address: v('address'),
    };
  }

  // 세그먼트(라디오) 오류 표시
  function markSegErrors(form, errors) {
    ['gender'].forEach((k) => {
      if (!errors[k]) return;
      const s = form.querySelector(`input[name="${k}"]`).closest('.seg');
      s.classList.add('is-invalid');
      let fb = s.parentElement.querySelector('.invalid-feedback');
      if (!fb) { fb = document.createElement('div'); fb.className = 'invalid-feedback'; s.parentElement.appendChild(fb); }
      fb.textContent = errors[k];
      fb.style.display = 'block';
    });
  }

  return { html, bind, fill, read, markSegErrors };
})();
