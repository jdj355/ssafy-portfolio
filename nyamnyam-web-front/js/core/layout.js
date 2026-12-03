/**
 * 공통 레이아웃: 상단 메뉴와 하단 정보
 * 로그인 상태에 따라 메뉴가 달라진다 (F310)
 */
const Layout = (() => {
  const MEMBER_MENU = [
    ['index.html', '오늘', 'home'],
    ['diets.html', '식단 기록', 'diets'],
    ['recommend.html', '식단 추천', 'recommend'],
    ['coach.html', 'AI 코치', 'coach'],
    ['challenges.html', '챌린지', 'challenges'],
    ['board.html', '게시판', 'board'],
    ['people.html', '사람들', 'people'],
  ];
  const GUEST_MENU = [
    ['index.html', '소개', 'home'],
    ['board.html', '게시판', 'board'],
    ['challenges.html', '챌린지', 'challenges'],
  ];

  function render(active) {
    const me = UserService.current();
    const menu = me ? MEMBER_MENU : GUEST_MENU;

    const links = menu.map(([href, label, key]) => `
      <li class="nav-item">
        <a class="nav-link ${key === active ? 'active' : ''}" href="${href}" ${key === active ? 'aria-current="page"' : ''}>${label}</a>
      </li>`).join('');

    const right = me
      ? `<div class="nav-user">
           <a href="mypage.html" class="${active === 'mypage' ? 'active' : ''}"><strong>${U.esc(me.name)}</strong>님</a>
           <span class="sep">·</span>
           <button type="button" class="btn-link-plain" id="logoutBtn">로그아웃</button>
         </div>`
      : `<div class="nav-user">
           <a href="login.html" class="${active === 'login' ? 'active' : ''}">로그인</a>
           <span class="sep">·</span>
           <a href="signup.html" class="${active === 'signup' ? 'active' : ''}">회원가입</a>
         </div>`;

    const header = document.getElementById('site-header');
    header.innerHTML = `
      <nav class="navbar navbar-expand-lg site-nav">
        <div class="container">
          <a class="brand" href="index.html">냠냠코치<small>식단 노트</small></a>
          <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav"
                  aria-controls="mainNav" aria-expanded="false" aria-label="메뉴 열기">
            <span class="toggler-lines"></span>
          </button>
          <div class="collapse navbar-collapse" id="mainNav">
            <ul class="navbar-nav me-auto">${links}</ul>
            ${right}
          </div>
        </div>
      </nav>`;

    const footer = document.getElementById('site-footer');
    if (footer) {
      footer.innerHTML = `
        <div class="container footer-inner">
          <span>냠냠코치 · SSAFY 16기 Web(Front) 관통 프로젝트</span>
          <span class="save-state" id="saveState"></span>
        </div>`;
      drawSaveState();
      DB.onChange(drawSaveState);
    }

    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', () => {
        const name = me.name;
        UserService.logout();
        UI.flash(`${name}님, 로그아웃되었습니다.`);
        location.href = 'index.html';
      });
    }

    UI.showFlash();
    return me;
  }

  /** 하단: 지금 데이터가 어디에 저장되는지 */
  function drawSaveState() {
    const el = document.getElementById('saveState');
    if (!el) return;
    const st = DB.status();
    const pending = DB.dirty().length;
    if (st === 'file') {
      el.innerHTML = `<i class="state-dot on"></i>JSON 파일에 자동 저장 중${DB.folderName() ? ` · ${U.esc(DB.folderName())} 폴더` : ""}`;
      return;
    }
    const msg = pending
      ? `<i class="state-dot warn"></i>JSON 파일에 아직 저장되지 않은 변경 ${pending}건`
      : '<i class="state-dot"></i>db/*.json 에서 불러옴';
    const action = st === 'permission'
      ? '<button type="button" class="btn-link-plain" data-db="reconnect">폴더 다시 연결</button>'
      : st === 'local'
        ? '<button type="button" class="btn-link-plain" data-db="connect">db 폴더 연결</button>'
        : '<a href="mypage.html#dataFiles">내려받기</a>';
    el.innerHTML = `${msg} · ${action}`;
    const btn = el.querySelector('[data-db]');
    if (btn) btn.addEventListener('click', connectFromUi);
  }

  async function connectFromUi() {
    try {
      const mode = DB.status() === 'permission' ? await DB.reconnect() : await DB.connect();
      UI.flash(mode === 'save' ? '지금 데이터를 JSON 파일에 저장했습니다. 이제 자동으로 저장됩니다.' : 'db 폴더를 연결했습니다. 이제 바뀔 때마다 JSON 파일에 저장됩니다.');
      location.reload();
    } catch (e) {
      if (e.name !== 'AbortError') UI.toast(e.message, 'error');
    }
  }

  /** 로그인이 필요한 페이지에서 호출. 비로그인이면 로그인 페이지로 보낸다. */
  function requireLogin() {
    const me = UserService.current();
    if (!me) {
      const here = location.pathname.split('/').pop() + location.search;
      UI.flash('로그인이 필요한 메뉴입니다.');
      location.replace(`login.html?next=${encodeURIComponent(here)}`);
      return null;
    }
    return me;
  }

  return { render, requireLogin, connectFromUi, drawSaveState };
})();
