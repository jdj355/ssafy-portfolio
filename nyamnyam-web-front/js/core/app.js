/**
 * 페이지 시작점
 * db/*.json 을 다 읽은 뒤에 각 페이지 코드를 실행한다.
 *   boot(() => { ...페이지 코드... });
 */
let leavingPage = false;
window.addEventListener('beforeunload', () => { leavingPage = true; });

function boot(page) {
  DB.ready()
    .then(page)
    .catch((err) => {
      if (leavingPage) return; // 읽는 도중 다른 페이지로 이동해서 끊긴 경우
      console.error(err);
      showLoadError(err);
    });
}

// JSON 파일을 못 읽었을 때 (대부분 file:// 로 열었거나 db 폴더가 없을 때)
function showLoadError(err) {
  const header = document.getElementById('site-header');
  if (header && !header.innerHTML) {
    header.innerHTML = '<nav class="site-nav"><div class="container"><span class="brand">냠냠코치<small>식단 노트</small></span></div></nav>';
  }
  const main = document.querySelector('main');
  if (!main) return;
  main.innerHTML = `
    <div class="page-narrow mx-auto">
      <div class="page-head"><div><h1>데이터 파일을 읽지 못했습니다</h1></div></div>
      <div class="sheet">
        <p class="callout tomato">${U.esc(err.message)}</p>
        <p>냠냠코치는 <code>db</code> 폴더의 JSON 파일을 읽어서 시작합니다. 둘 중 하나로 열어 주세요.</p>
        <ol class="mb-3">
          <li>VS Code에서 <b>Live Server</b>로 <code>index.html</code> 열기</li>
          <li>Chrome·Edge에서 아래 버튼으로 프로젝트의 <code>db</code> 폴더 직접 연결하기</li>
        </ol>
        <button type="button" class="btn btn-ink" id="bootConnect" ${DB.supported() ? '' : 'disabled'}>db 폴더 연결</button>
      </div>
    </div>`;
  const btn = document.getElementById('bootConnect');
  if (btn) btn.addEventListener('click', async () => {
    try {
      await DB.connect();
      location.reload();
    } catch (e) {
      if (e.name !== 'AbortError') UI.toast(e.message, 'error');
    }
  });
}
