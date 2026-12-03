/* 게시글 보기 (F314) + 좋아요 + 댓글 (F315) — db/community.json */
boot(() => {
  const me = Layout.render('board');
  const id = U.param('id');
  const root = U.$('#postView');
  let post = BoardService.getPost(id);

  if (!post) {
    root.innerHTML = UI.empty('글을 찾을 수 없습니다. 삭제되었을 수 있어요.', '<a class="btn btn-line" href="board.html">목록으로</a>');
    U.$('#commentSection').hidden = true;
    return;
  }

  // 같은 탭에서 새로고침할 때마다 조회수가 오르지 않게
  const viewedKey = `nn.viewed.${post.id}`;
  try {
    if (!sessionStorage.getItem(viewedKey)) { BoardService.addView(post.id); sessionStorage.setItem(viewedKey, '1'); }
  } catch (e) { /* noop */ }
  post = BoardService.getPost(id);

  function dietCard(dietId) {
    const d = DietService.getDiet(dietId);
    if (!d) return '<div class="callout mb-3">첨부한 식단이 삭제되었습니다.</div>';
    const owner = UserService.getUser(d.userId);
    if (!owner) return '';
    const a = DietService.analyze(d.foods, d.type, owner);
    return `<div class="diet-attach">
      <div class="stamp sm ${UI.scoreClass(a.score)}"><b>${a.score}</b></div>
      <div class="flex-grow-1">
        <div class="small-note">${U.prettyDate(d.date)} ${d.type} · ${U.num(a.sum.calories)}kcal · 단백질 ${U.num(a.sum.protein, 1)}g</div>
        <div>${d.foods.map((f) => `${U.esc(FoodService.label(f))}${(f.amount || 1) !== 1 ? ` ×${f.amount}` : ''}`).join(', ')}</div>
        <div class="small-note">탄 ${Math.round(a.ratio.c)} : 단 ${Math.round(a.ratio.p)} : 지 ${Math.round(a.ratio.f)}</div>
      </div>
    </div>`;
  }

  function drawPost() {
    const mine = BoardService.isOwner(post, me);
    const liked = BoardService.isLiked(post, me);
    root.innerHTML = `
      <article>
        <header class="post-head">
          <a class="small-note" href="board.html?board=${encodeURIComponent(post.category)}">${BoardService.BOARDS[post.category] || U.esc(post.category)}</a>
          <h1>${U.esc(post.title)}</h1>
          <div class="post-meta">
            <span><b>${U.esc(post.author)}</b></span>
            <span>${U.esc(post.date)}${post.updatedAt ? ' (수정됨)' : ''}</span>
            <span>조회 ${post.views || 0}</span>
          </div>
        </header>
        ${post.dietId ? dietCard(post.dietId) : ''}
        <div class="post-body">${U.esc(post.content)}</div>
        <div class="like-row">
          <button type="button" class="btn btn-sm ${liked ? 'btn-ink' : 'btn-line'}" id="likeBtn" aria-pressed="${liked}">
            좋아요 <b>${post.likes || 0}</b>
          </button>
        </div>
        <footer class="post-foot">
          <a class="btn btn-line btn-sm" href="board.html?board=${encodeURIComponent(post.category)}">목록</a>
          ${mine ? `<span><a class="btn btn-quiet btn-sm" href="post-form.html?id=${post.id}">수정</a>
            <button type="button" class="btn btn-quiet btn-sm text-danger-ink" id="delPost">삭제</button></span>` : ''}
        </footer>
      </article>`;

    U.$('#likeBtn').addEventListener('click', () => {
      if (!me) { location.href = `login.html?next=${encodeURIComponent(`post.html?id=${post.id}`)}`; return; }
      BoardService.toggleLike(post.id, me);
      post = BoardService.getPost(post.id);
      drawPost();
    });

    const del = U.$('#delPost');
    if (del) del.addEventListener('click', async () => {
      if (!(await UI.confirm('이 글과 달린 댓글을 모두 삭제할까요?', { title: '글 삭제', okText: '삭제', danger: true }))) return;
      BoardService.deletePost(post.id, me);
      UI.flash('글을 삭제했습니다.');
      location.href = `board.html?board=${encodeURIComponent(post.category)}`;
    });
  }

  // ---------- 댓글 ----------
  const listEl = U.$('#comments');
  let editingId = null;

  function drawComments() {
    const list = BoardService.commentsOf(post.id);
    U.$('#commentCount').textContent = list.length;
    listEl.innerHTML = list.length ? list.map((c) => {
      const mine = BoardService.isOwner(c, me);
      const isWriter = c.authorId ? c.authorId === post.authorId : c.author === post.author;
      if (c.id === editingId) {
        return `<li class="comment editing" data-id="${c.id}">
          <div class="c-head"><b>${U.esc(c.author)}</b></div>
          <textarea class="form-control edit-text" rows="2" maxlength="300">${U.esc(c.content)}</textarea>
          <div class="c-actions mt-2">
            <button type="button" class="btn btn-ink btn-sm save-edit">저장</button>
            <button type="button" class="btn btn-quiet btn-sm cancel-edit">취소</button>
          </div>
        </li>`;
      }
      return `<li class="comment" data-id="${c.id}">
        <div class="c-head">
          <b>${U.esc(c.author)}</b>${isWriter ? ' <span class="tag mute">글쓴이</span>' : ''}
          <span class="small-note">${U.esc(c.date)}${c.updatedAt ? ' · 수정됨' : ''}</span>
          ${mine ? `<span class="c-actions ms-auto">
            <button type="button" class="btn-link-plain edit-c">수정</button>
            <button type="button" class="btn-link-plain del-c">삭제</button></span>` : ''}
        </div>
        <p class="c-body">${U.esc(c.content)}</p>
      </li>`;
    }).join('') : '<li class="muted py-3">첫 댓글을 남겨 보세요.</li>';
  }

  listEl.addEventListener('click', async (e) => {
    const li = e.target.closest('li[data-id]');
    if (!li) return;
    const cid = Number(li.dataset.id);
    if (e.target.closest('.edit-c')) {
      editingId = cid; drawComments();
      const ta = U.$('.edit-text', listEl); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
    } else if (e.target.closest('.cancel-edit')) {
      editingId = null; drawComments();
    } else if (e.target.closest('.save-edit')) {
      const r = BoardService.updateComment(post.id, cid, U.$('.edit-text', li).value, me);
      if (!r.ok) { UI.toast(r.message, 'error'); return; }
      editingId = null; drawComments(); UI.toast('댓글을 수정했습니다.');
    } else if (e.target.closest('.del-c')) {
      if (!(await UI.confirm('댓글을 삭제할까요?', { okText: '삭제', danger: true }))) return;
      BoardService.deleteComment(post.id, cid, me);
      drawComments(); UI.toast('댓글을 삭제했습니다.');
    }
  });

  const cForm = U.$('#commentForm');
  if (!me) {
    cForm.innerHTML = `<p class="muted mb-0"><a href="login.html?next=${encodeURIComponent(`post.html?id=${post.id}`)}">로그인</a>하면 댓글을 쓸 수 있습니다.</p>`;
  } else {
    const ta = cForm.elements.content;
    const counter = U.$('#cCounter');
    ta.addEventListener('input', () => { counter.textContent = `${ta.value.length}/300`; UI.valid(ta); });
    ta.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) cForm.requestSubmit();
    });
    cForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const r = BoardService.addComment(post.id, ta.value, me);
      if (!r.ok) { UI.invalid(ta, r.message); return; }
      ta.value = '';
      counter.textContent = '0/300';
      drawComments();
      listEl.lastElementChild.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });
  }

  drawPost();
  drawComments();
});
