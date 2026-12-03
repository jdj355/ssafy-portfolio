/* 로그인 (F310) */
boot(() => {
  const me = Layout.render('login');
  const next = U.param('next') || 'index.html';
  const safeNext = /^[\w-]+\.html(\?.*)?$/.test(next) ? next : 'index.html';
  if (me) { location.replace(safeNext); return; }

  const form = U.$('#loginForm');
  const msg = U.$('#loginMsg');

  form.addEventListener('input', (e) => { UI.valid(e.target); msg.hidden = true; });

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const userId = form.elements.userId.value.trim();
    const password = form.elements.password.value;

    const errors = {};
    if (!userId) errors.userId = '아이디를 입력해주세요.';
    else if (!UserService.ID_RULE.test(userId)) errors.userId = '영문과 숫자로 4~12자여야 합니다.';
    if (!password) errors.password = '비밀번호를 입력해주세요.';
    if (!UI.showErrors(form, errors)) return;

    try {
      const user = UserService.login(userId, password);
      UI.flash(`${user.name}님, 로그인되었습니다.`);
      location.href = safeNext;
    } catch (err) {
      if (err instanceof LoginError) {
        msg.textContent = err.message;
        msg.hidden = false;
        form.elements.password.value = '';
        form.elements.password.focus();
      } else {
        throw err;
      }
    }
  });

  U.$('#fillDemo').addEventListener('click', () => {
    form.elements.userId.value = 'ssafy';
    form.elements.password.value = 'ssafy1234';
    UI.clearErrors(form);
    msg.hidden = true;
  });
});
