/* 사람들: 팔로우 추가 · 취소 · 목록 조회 (F311) */
boot(() => {
  Layout.render('people');
  const me = Layout.requireLogin();
  if (!me) return;

  let tab = ['all', 'following', 'followers'].includes(U.param('tab')) ? U.param('tab') : 'all';

  function draw() {
    const q = U.$('#q').value.trim();
    const following = UserService.following(me.userId);
    const followers = UserService.followers(me.userId);
    const counts = { all: UserService.list().length - 1, following: following.length, followers: followers.length };

    U.$$('#tabs [data-tab]').forEach((b) => {
      b.classList.toggle('active', b.dataset.tab === tab);
      b.querySelector('.count').textContent = counts[b.dataset.tab];
    });

    let list = tab === 'following' ? following : tab === 'followers' ? followers : UserService.list().filter((u) => u.userId !== me.userId);
    if (q) list = list.filter((u) => u.name.includes(q) || u.userId.toLowerCase().includes(q.toLowerCase()));

    const box = U.$('#peopleList');
    if (!list.length) {
      box.innerHTML = UI.empty({
        all: '검색 결과가 없습니다.',
        following: '아직 팔로우한 사람이 없습니다. 전체 회원 탭에서 찾아보세요.',
        followers: '아직 나를 팔로우한 사람이 없습니다.',
      }[q ? 'all' : tab]);
      return;
    }

    box.innerHTML = `<ul class="people">${list.map((u) => {
      const on = UserService.isFollowing(me.userId, u.userId);
      const followsMe = (u.following || []).includes(me.userId);
      const posts = BoardService.postsBy(u).length;
      const chs = ChallengeService.joinedBy(u.userId).length;
      return `<li>
        <div class="avatar" aria-hidden="true">${U.esc(u.name.slice(0, 1))}</div>
        <div class="who">
          <div><b>${U.esc(u.name)}</b> <span class="small-note">@${U.esc(u.userId)}</span>
            ${u.role === 'expert' ? '<span class="tag leaf ms-1">전문가</span>' : ''}
            ${followsMe ? '<span class="tag mute ms-1">나를 팔로우</span>' : ''}</div>
          <div class="small-note">${UserService.GOALS[u.goal].label} 중 · 글 ${posts} · 챌린지 ${chs} · 팔로워 ${UserService.followers(u.userId).length}</div>
        </div>
        <button type="button" class="btn btn-sm ${on ? 'btn-line on' : 'btn-line'} follow-btn" data-id="${U.esc(u.userId)}" aria-pressed="${on}">
          ${on ? '팔로잉' : (followsMe ? '맞팔로우' : '팔로우')}
        </button>
      </li>`;
    }).join('')}</ul>`;
  }

  U.$('#peopleList').addEventListener('click', async (e) => {
    const b = e.target.closest('.follow-btn');
    if (!b) return;
    const target = UserService.getUser(b.dataset.id);
    if (UserService.isFollowing(me.userId, target.userId)) {
      if (!(await UI.confirm(`${target.name}님 팔로우를 취소할까요?`, { okText: '팔로우 취소' }))) return;
      UserService.unfollow(me.userId, target.userId);
      UI.toast(`${target.name}님 팔로우를 취소했습니다.`);
    } else {
      UserService.follow(me.userId, target.userId);
      UI.toast(`${target.name}님을 팔로우했습니다.`);
    }
    draw();
  });

  U.$('#tabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-tab]');
    if (!b) return;
    tab = b.dataset.tab;
    history.replaceState(null, '', `people.html?tab=${tab}`);
    draw();
  });
  U.$('#q').addEventListener('input', draw);
  U.$('#searchForm').addEventListener('submit', (e) => e.preventDefault());

  draw();
});
