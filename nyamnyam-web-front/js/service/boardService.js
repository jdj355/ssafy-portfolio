/**
 * 커뮤니티 (F314 게시판, F315 댓글)
 * 파일: db/community.json  { "posts": [ Post, ... ] }
 *
 * Post   : { id, title, content, author, date, category, likes, comments: Comment[],
 *            authorId?, dietId?, views?, likedBy?, updatedAt? }
 * Comment: { id, author, content, date, authorId?, updatedAt? }
 *
 * author 는 화면에 보이는 이름이다. 웹에서 새로 쓴 글·댓글에는 authorId(회원 아이디)를 함께 남기고,
 * authorId 가 없는 기존 데이터는 이름이 같은 회원을 글쓴이로 본다.
 */
const BoardService = (() => {
  const posts = Repo('nn.posts');

  // category 값 → 화면 이름 (community.json 의 '식단', '정보', '질문' + 자유)
  const BOARDS = {
    식단: '식단 공유',
    정보: '정보',
    질문: '질문',
    자유: '자유',
  };

  function isOwner(item, user) {
    if (!item || !user) return false;
    return item.authorId ? item.authorId === user.userId : item.author === user.name;
  }

  function canWrite(board, user) { return !!user && !!BOARDS[board]; }

  function validatePost(p) {
    const e = {};
    if (!BOARDS[p.category]) e.category = '게시판을 골라주세요.';
    if (!p.title || !p.title.trim()) e.title = '제목을 입력해주세요.';
    else if (p.title.trim().length > 60) e.title = '제목은 60자까지 쓸 수 있습니다.';
    if (!p.content || p.content.trim().length < 5) e.content = '내용을 5자 이상 써주세요.';
    return e;
  }

  // 날짜 최신순, 같은 날이면 번호 큰 순
  function sortPosts(list) {
    return list.sort((a, b) => String(b.date).localeCompare(String(a.date)) || b.id - a.id);
  }

  function listPosts(category, query = '') {
    const q = query.trim();
    return sortPosts(posts.all()
      .filter((p) => !category || p.category === category)
      .filter((p) => !q || p.title.includes(q) || p.content.includes(q)));
  }

  function postsBy(user) { return posts.all().filter((p) => isOwner(p, user)); }

  function getPost(id) { return posts.get(Number(id)); }

  function addView(id) {
    const p = getPost(id);
    if (!p) return;
    p.views = (p.views || 0) + 1;
    posts.save(p);
  }

  function createPost(p, user) {
    const errors = validatePost(p);
    if (Object.keys(errors).length) return { ok: false, errors };
    const post = {
      id: posts.nextId(),
      title: p.title.trim(),
      content: p.content.trim(),
      author: user.name,
      date: U.today(),
      category: p.category,
      likes: 0,
      comments: [],
      authorId: user.userId,
    };
    if (p.dietId) post.dietId = Number(p.dietId);
    posts.save(post);
    return { ok: true, post };
  }

  function updatePost(id, p, user) {
    const saved = getPost(id);
    if (!isOwner(saved, user)) return { ok: false, errors: { _: '수정할 수 없는 글입니다.' } };
    const errors = validatePost(p);
    if (Object.keys(errors).length) return { ok: false, errors };
    const post = {
      ...saved,
      title: p.title.trim(),
      content: p.content.trim(),
      category: p.category,
      updatedAt: new Date().toISOString(),
    };
    if (p.dietId) post.dietId = Number(p.dietId);
    else delete post.dietId;
    posts.save(post);
    return { ok: true, post };
  }

  function deletePost(id, user) {
    const p = getPost(id);
    if (!isOwner(p, user)) return false;
    return posts.remove(p.id);
  }

  // 좋아요: likes 숫자는 파일 형식 그대로 두고, 누가 눌렀는지는 likedBy 에 남긴다
  function toggleLike(id, user) {
    const p = getPost(id);
    if (!p || !user) return null;
    const liked = (p.likedBy || []).includes(user.userId);
    p.likedBy = liked ? p.likedBy.filter((u) => u !== user.userId) : [...(p.likedBy || []), user.userId];
    p.likes = Math.max(0, (Number(p.likes) || 0) + (liked ? -1 : 1));
    posts.save(p);
    return { liked: !liked, likes: p.likes };
  }
  function isLiked(post, user) { return !!user && (post.likedBy || []).includes(user.userId); }

  // ---- 댓글 (글 안의 comments 배열) ----
  function commentsOf(postId) {
    const p = getPost(postId);
    return p ? [...(p.comments || [])].sort((a, b) => a.id - b.id) : [];
  }
  function commentCount(postId) { return commentsOf(postId).length; }

  function addComment(postId, content, user) {
    const text = (content || '').trim();
    if (!text) return { ok: false, message: '댓글 내용을 입력해주세요.' };
    if (text.length > 300) return { ok: false, message: '댓글은 300자까지 쓸 수 있습니다.' };
    const p = getPost(postId);
    if (!p) return { ok: false, message: '글을 찾을 수 없습니다.' };
    const list = p.comments || [];
    const c = {
      id: list.length ? Math.max(...list.map((x) => x.id)) + 1 : 1,
      author: user.name,
      content: text,
      date: U.today(),
      authorId: user.userId,
    };
    p.comments = [...list, c];
    posts.save(p);
    return { ok: true, comment: c };
  }

  function updateComment(postId, commentId, content, user) {
    const p = getPost(postId);
    const c = p && (p.comments || []).find((x) => x.id === Number(commentId));
    const text = (content || '').trim();
    if (!isOwner(c, user)) return { ok: false, message: '수정할 수 없는 댓글입니다.' };
    if (!text) return { ok: false, message: '댓글 내용을 입력해주세요.' };
    c.content = text.slice(0, 300);
    c.updatedAt = new Date().toISOString();
    posts.save(p);
    return { ok: true, comment: c };
  }

  function deleteComment(postId, commentId, user) {
    const p = getPost(postId);
    const c = p && (p.comments || []).find((x) => x.id === Number(commentId));
    if (!isOwner(c, user)) return false;
    p.comments = p.comments.filter((x) => x !== c);
    posts.save(p);
    return true;
  }

  return {
    BOARDS, canWrite, isOwner,
    listPosts, postsBy, getPost, addView, createPost, updatePost, deletePost, toggleLike, isLiked,
    commentsOf, commentCount, addComment, updateComment, deleteComment,
    _posts: posts,
  };
})();
