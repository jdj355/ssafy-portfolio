/* 회원가입 (F306) */
boot(() => {
  const me = Layout.render('signup');
  if (me) { location.replace('index.html'); return; }

  const form = U.$('#signupForm');
  form.insertAdjacentHTML('afterbegin', ProfileForm.html({ signup: true }));
  const diseases = ProfileForm.bind(form);
  form.elements.gender[0].checked = false;
  form.querySelector('#smoking-n').checked = true;
  form.querySelector('#drinking-n').checked = true;
  form.elements.goal.value = 'keep';
  form.elements.activity.value = '1.375';

  const idInput = form.elements.userId;
  const idHint = U.$('#idHint');
  let checkedId = '';

  function checkId() {
    const id = idInput.value.trim();
    idHint.className = 'form-text';
    if (!UserService.ID_RULE.test(id)) {
      UI.invalid(idInput, '영문과 숫자로 4~12자여야 합니다.');
      checkedId = '';
      return false;
    }
    if (UserService._repo.has(id)) {
      UI.invalid(idInput, '이미 사용 중인 아이디입니다.');
      checkedId = '';
      return false;
    }
    UI.valid(idInput);
    idHint.textContent = '사용할 수 있는 아이디입니다.';
    idHint.classList.add('ok-text');
    checkedId = id;
    return true;
  }

  U.$('#checkIdBtn').addEventListener('click', checkId);
  idInput.addEventListener('input', () => { checkedId = ''; idHint.textContent = ''; });

  // 비밀번호 확인 칸은 입력하는 동안 바로 비교
  form.elements.password2.addEventListener('input', () => {
    const a = form.elements.password.value;
    const b = form.elements.password2.value;
    if (b && a !== b) UI.invalid(form.elements.password2, '비밀번호가 서로 다릅니다.');
    else UI.valid(form.elements.password2);
  });

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = ProfileForm.read(form);
    data.diseaseList = diseases.get();

    const errors = UserService.validate(data);
    if (!errors.password && data.password !== data.password2) errors.password2 = '비밀번호가 서로 다릅니다.';
    if (!errors.userId && checkedId !== data.userId) errors.userId = '아이디 중복 확인을 해주세요.';

    UI.showErrors(form, errors);
    ProfileForm.markSegErrors(form, errors);
    if (Object.keys(errors).length) return;

    const result = UserService.add(data);
    if (!result.ok) { UI.showErrors(form, result.errors); return; }

    UserService.login(data.userId, data.password);
    UI.flash(`${result.user.name}님, 가입을 환영합니다. 첫 식사를 기록해 보세요.`);
    location.href = 'index.html';
  });
});
