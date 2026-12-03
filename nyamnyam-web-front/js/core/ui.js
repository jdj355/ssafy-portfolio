/** 화면 공통 동작: 알림, 확인창, 폼 오류 표시 */
const UI = {
  toast(message, type = '') {
    let el = document.getElementById('toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'toast';
      el.className = 'note-toast';
      el.setAttribute('role', 'status');
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.dataset.type = type;
    el.classList.add('show');
    clearTimeout(UI._timer);
    UI._timer = setTimeout(() => el.classList.remove('show'), 2600);
  },

  // 페이지 이동 후에 보여줄 메시지
  flash(message, type = '') {
    try { sessionStorage.setItem('nn.flash', JSON.stringify({ message, type })); } catch (e) { /* noop */ }
  },
  showFlash() {
    try {
      const raw = sessionStorage.getItem('nn.flash');
      if (!raw) return;
      sessionStorage.removeItem('nn.flash');
      const { message, type } = JSON.parse(raw);
      setTimeout(() => UI.toast(message, type), 150);
    } catch (e) { /* noop */ }
  },

  /** 부트스트랩 모달로 만든 확인창. Promise<boolean> */
  confirm(message, { title = '확인', okText = '확인', danger = false } = {}) {
    let modalEl = document.getElementById('confirmModal');
    if (!modalEl) {
      modalEl = document.createElement('div');
      modalEl.id = 'confirmModal';
      modalEl.className = 'modal fade';
      modalEl.tabIndex = -1;
      modalEl.innerHTML = `
        <div class="modal-dialog modal-dialog-centered modal-sm">
          <div class="modal-content">
            <div class="modal-body">
              <p class="confirm-title"></p>
              <p class="confirm-msg"></p>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn btn-quiet" data-bs-dismiss="modal">취소</button>
              <button type="button" class="btn confirm-ok"></button>
            </div>
          </div>
        </div>`;
      document.body.appendChild(modalEl);
    }
    modalEl.querySelector('.confirm-title').textContent = title;
    modalEl.querySelector('.confirm-msg').textContent = message;
    const ok = modalEl.querySelector('.confirm-ok');
    ok.textContent = okText;
    ok.className = `btn confirm-ok ${danger ? 'btn-danger-line' : 'btn-ink'}`;

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    return new Promise((resolve) => {
      let result = false;
      const onOk = () => { result = true; modal.hide(); };
      ok.addEventListener('click', onOk, { once: true });
      modalEl.addEventListener('hidden.bs.modal', () => {
        ok.removeEventListener('click', onOk);
        resolve(result);
      }, { once: true });
      modal.show();
    });
  },

  // 폼 검증 메시지 (Bootstrap .is-invalid 사용)
  invalid(input, message) {
    input.classList.add('is-invalid');
    const holder = input.closest('.field') || input.parentElement;
    let fb = holder.querySelector('.invalid-feedback');
    if (!fb) {
      fb = document.createElement('div');
      fb.className = 'invalid-feedback';
      holder.appendChild(fb);
    }
    fb.textContent = message;
    fb.style.display = 'block';
  },
  valid(input) {
    input.classList.remove('is-invalid');
    const holder = input.closest('.field') || input.parentElement;
    const fb = holder.querySelector('.invalid-feedback');
    if (fb) fb.style.display = 'none';
  },
  clearErrors(form) {
    form.querySelectorAll('.is-invalid').forEach((el) => el.classList.remove('is-invalid'));
    form.querySelectorAll('.invalid-feedback').forEach((el) => { el.style.display = 'none'; });
  },
  // errors: { 필드name: 메시지 } → 해당 input에 표시, 첫 칸으로 포커스
  showErrors(form, errors) {
    UI.clearErrors(form);
    const names = Object.keys(errors);
    names.forEach((name) => {
      const input = form.elements[name];
      const el = input instanceof RadioNodeList ? input[0] : input;
      if (el) UI.invalid(el, errors[name]);
    });
    if (names.length) {
      const first = form.elements[names[0]];
      const el = first instanceof RadioNodeList ? first[0] : first;
      if (el && el.focus) el.focus();
    }
    return names.length === 0;
  },

  empty(text, action = '') {
    return `<div class="empty"><p>${text}</p>${action}</div>`;
  },

  mealTag(type) {
    const cls = { 아침: 'm-breakfast', 점심: 'm-lunch', 저녁: 'm-dinner', 간식: 'm-snack' }[type] || '';
    return `<span class="tag ${cls}">${U.esc(type)}</span>`;
  },

  scoreClass(score) {
    if (score >= 85) return 'good';
    if (score >= 70) return 'fine';
    if (score >= 50) return 'warn';
    return 'bad';
  },
};
