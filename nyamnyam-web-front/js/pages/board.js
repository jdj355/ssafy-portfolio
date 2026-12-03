/* 게시판 목록 (F314) — db/community.json */
boot(() => {
  const me = Layout.render('board');
  let board = U.param('board') || '';
  if (board && !BoardService.BOARDS[board]) board = '';
  const PAGE = 10;
  let page = 1;

  const tabs = U.$('#boardTabs');
  tabs.innerHTML = [['', '전체'], ...Object.entries(BoardService.BOARDS)]
    .map(([k, label]) => `<button type="button" data-board="${U.esc(k)}">${label}<span class="count">${BoardService.listPosts(k).length}</span></button>`).join('');

  const writeBtn = U.$('#writeBtn');
  function writeHref() {
    return me ? `post-form.html${board ? `?board=${encodeURIComponent(board)}` : ''}` : 'login.html?next=board.html';
  }

  const DESC = {
    '': '식단 이야기를 나누는 곳입니다.',
    식단: '직접 먹은 식단을 공유합니다. 식단 기록을 첨부할 수 있어요.',
    정보: '식단·운동에 도움이 되는 정보를 나눕니다.',
    질문: '궁금한 점을 물어보세요.',
    자유: '무엇이든 편하게 이야기해요.',
  };

  function draw() {
    U.$$('button', tabs).forEach((b) => b.classList.toggle('active', b.dataset.board === board));
    writeBtn.href = writeHref();
    const q = U.$('#q').value;
    const list = BoardService.listPosts(board, q);
    const pages = Math.max(1, Math.ceil(list.length / PAGE));
    page = Math.min(page, pages);
    const slice = list.slice((page - 1) * PAGE, page * PAGE);

    U.$('#boardDesc').textContent = DESC[board];

    const rows = U.$('#postRows');
    if (!slice.length) {
      rows.innerHTML = `<tr><td colspan="5">${UI.empty(q ? `"${U.esc(q)}" 검색 결과가 없습니다.` : '아직 글이 없습니다. 첫 글을 남겨 보세요.')}</td></tr>`;
    } else {
      rows.innerHTML = slice.map((p) => {
        const cc = BoardService.commentCount(p.id);
        return `<tr class="clickable" data-id="${p.id}">
          <td class="num muted d-none d-md-table-cell">${p.id}</td>
          <td class="post-title-cell">
            ${!board ? `<span class="tag mute me-1">${BoardService.BOARDS[p.category] || U.esc(p.category)}</span>` : ''}
            <a href="post.html?id=${p.id}">${U.esc(p.title)}</a>
            ${cc ? `<span class="c-count">[${cc}]</span>` : ''}
            ${p.dietId ? '<span class="tag leaf ms-1">식단</span>' : ''}
            <div class="small-note d-md-none">${U.esc(p.author)} · ${U.esc(p.date)} · 좋아요 ${p.likes || 0}</div>
          </td>
          <td class="d-none d-md-table-cell">${U.esc(p.author)}</td>
          <td class="num muted d-none d-md-table-cell">${U.esc(String(p.date).slice(2).replace(/-/g, '.'))}</td>
          <td class="num muted d-none d-md-table-cell">${p.likes || 0}</td>
        </tr>`;
      }).join('');
    }

    U.$('#pager').innerHTML = pages > 1
      ? Array.from({ length: pages }, (_, i) => `<button type="button" class="${i + 1 === page ? 'active' : ''}" data-page="${i + 1}">${i + 1}</button>`).join('')
      : '';
  }

  tabs.addEventListener('click', (e) => {
    const b = e.target.closest('[data-board]');
    if (!b) return;
    board = b.dataset.board;
    page = 1;
    history.replaceState(null, '', board ? `board.html?board=${encodeURIComponent(board)}` : 'board.html');
    draw();
  });
  U.$('#postRows').addEventListener('click', (e) => {
    if (e.target.closest('a')) return;
    const tr = e.target.closest('tr[data-id]');
    if (tr) location.href = `post.html?id=${tr.dataset.id}`;
  });
  U.$('#searchForm').addEventListener('submit', (e) => { e.preventDefault(); page = 1; draw(); });
  U.$('#q').addEventListener('input', () => { page = 1; draw(); });
  U.$('#pager').addEventListener('click', (e) => {
    const b = e.target.closest('[data-page]');
    if (b) { page = Number(b.dataset.page); draw(); }
  });

  draw();
});
