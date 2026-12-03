/**
 * 회원 관리 (자바 UserManager / UserManagerImpl 을 옮긴 것)
 *   add / getUser / update / delete / login / logout
 * + 팔로우, 권장 섭취량 계산
 */

// 자바의 LoginException 과 같은 역할
class LoginError extends Error {
  constructor(userId) {
    super('아이디 또는 비밀번호를 확인해주세요.');
    this.name = 'LoginError';
    this.userId = userId;
  }
}

const UserService = (() => {
  const repo = Repo('nn.users', 'userId');
  const SESSION_KEY = 'nn.session';

  const ID_RULE = /^[a-zA-Z0-9]{4,12}$/; // UserTest.java 의 아이디 규칙 그대로
  const PW_RULE = /^(?=.*[A-Za-z])(?=.*\d).{6,20}$/;
  const PHONE_RULE = /^01[016789]-?\d{3,4}-?\d{4}$/;
  const EMAIL_RULE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  const ACTIVITY = {
    '1.2': '거의 앉아서 지냄',
    '1.375': '가벼운 운동 (주 1~3회)',
    '1.55': '보통 운동 (주 3~5회)',
    '1.725': '많이 움직임 (거의 매일)',
  };

  // 목표별 칼로리 보정과 탄·단·지 비율(%)
  const GOALS = {
    lose: { label: '체중 감량', kcal: 0.85, macro: { c: 40, p: 30, f: 30 } },
    keep: { label: '체중 유지', kcal: 1.0, macro: { c: 50, p: 20, f: 30 } },
    gain: { label: '근육 늘리기', kcal: 1.1, macro: { c: 50, p: 30, f: 20 } },
    sugar: { label: '혈당 관리', kcal: 1.0, macro: { c: 40, p: 25, f: 35 } },
  };

  /** 입력값 검사. 오류가 있으면 { 필드: 메시지 } */
  function validate(u, { isNew = true } = {}) {
    const e = {};
    if (isNew) {
      if (!u.userId) e.userId = '아이디를 입력해주세요.';
      else if (!ID_RULE.test(u.userId)) e.userId = '영문과 숫자로 4~12자여야 합니다.';
      else if (repo.has(u.userId)) e.userId = '이미 사용 중인 아이디입니다.';
    }
    if (isNew || u.password) {
      if (!u.password) e.password = '비밀번호를 입력해주세요.';
      else if (!PW_RULE.test(u.password)) e.password = '영문과 숫자를 섞어 6~20자로 입력해주세요.';
    }
    if (!u.name || !u.name.trim()) e.name = '이름을 입력해주세요.';
    if (!['M', 'F'].includes(u.gender)) e.gender = '성별을 선택해주세요.';
    if (!(u.age >= 1 && u.age <= 120)) e.age = '나이는 1~120 사이로 입력해주세요.';
    if (!(u.height >= 100 && u.height <= 230)) e.height = '키는 100~230cm 사이로 입력해주세요.';
    if (!(u.weight >= 20 && u.weight <= 250)) e.weight = '몸무게는 20~250kg 사이로 입력해주세요.';
    if (u.phoneNumber && !PHONE_RULE.test(u.phoneNumber)) e.phoneNumber = '010-1234-5678 형식으로 입력해주세요.';
    if (u.email && !EMAIL_RULE.test(u.email)) e.email = '이메일 형식이 올바르지 않습니다.';
    return e;
  }

  function add(u) {
    const errors = validate(u);
    if (Object.keys(errors).length) return { ok: false, errors };
    const now = new Date().toISOString();
    const user = {
      userId: u.userId,
      password: u.password,
      name: u.name.trim(),
      gender: u.gender,
      age: Number(u.age),
      height: Number(u.height),
      weight: Number(u.weight),
      activity: u.activity || '1.375',
      goal: u.goal || 'keep',
      smoking: u.smoking || 'n',
      drinking: u.drinking || 'n',
      diseaseList: u.diseaseList || [],
      phoneNumber: u.phoneNumber || '',
      email: u.email || '',
      address: u.address || '',
      role: u.role || 'member',
      following: [],
      delYn: 'N',
      loginStatus: 'N',
      regDate: now,
      modDate: now,
    };
    repo.save(user);
    return { ok: true, user };
  }

  // 탈퇴(delYn = Y) 회원은 없는 회원으로 본다
  function getUser(userId) {
    const u = repo.get(userId);
    return u && u.delYn !== 'Y' ? u : null;
  }

  function list() { return repo.all().filter((u) => u.delYn !== 'Y'); }

  function update(userId, patch) {
    const u = getUser(userId);
    if (!u) return { ok: false, errors: { _: '회원을 찾을 수 없습니다.' } };
    const next = { ...u, ...patch };
    if (!patch.password) next.password = u.password;
    const errors = validate(next, { isNew: false });
    if (patch.password === '') delete errors.password;
    if (Object.keys(errors).length) return { ok: false, errors };
    next.age = Number(next.age);
    next.height = Number(next.height);
    next.weight = Number(next.weight);
    next.modDate = new Date().toISOString();
    repo.save(next);
    return { ok: true, user: next };
  }

  // 명세 F309: 삭제 대신 비활성화
  function remove(userId) {
    const u = getUser(userId);
    if (!u) return false;
    u.delYn = 'Y';
    u.loginStatus = 'N';
    u.modDate = new Date().toISOString();
    repo.save(u);
    if (Store.read(SESSION_KEY, null) === userId) Store.remove(SESSION_KEY);
    // 다른 회원의 팔로잉 목록에서도 빼 준다
    list().forEach((other) => {
      if ((other.following || []).includes(userId)) {
        other.following = other.following.filter((id) => id !== userId);
        repo.save(other);
      }
    });
    return true;
  }

  function login(userId, password) {
    const u = getUser(userId);
    if (!u || u.password !== password) throw new LoginError(userId);
    u.loginStatus = 'Y';
    repo.save(u);
    Store.write(SESSION_KEY, userId);
    return u;
  }

  function logout() {
    const userId = Store.read(SESSION_KEY, null);
    if (!userId) return false;
    const u = repo.get(userId);
    if (u) { u.loginStatus = 'N'; repo.save(u); }
    Store.remove(SESSION_KEY);
    return true;
  }

  function current() {
    const userId = Store.read(SESSION_KEY, null);
    return userId ? getUser(userId) : null;
  }

  // ---- 팔로우 (F311) ----
  function follow(meId, targetId) {
    const me = getUser(meId);
    if (!me || !getUser(targetId) || meId === targetId) return false;
    me.following = [...new Set([...(me.following || []), targetId])];
    repo.save(me);
    return true;
  }
  function unfollow(meId, targetId) {
    const me = getUser(meId);
    if (!me) return false;
    me.following = (me.following || []).filter((id) => id !== targetId);
    repo.save(me);
    return true;
  }
  function isFollowing(meId, targetId) {
    const me = getUser(meId);
    return !!me && (me.following || []).includes(targetId);
  }
  function following(userId) {
    const u = getUser(userId);
    return u ? (u.following || []).map(getUser).filter(Boolean) : [];
  }
  function followers(userId) {
    return list().filter((u) => (u.following || []).includes(userId));
  }

  // ---- 권장 섭취량 ----
  // Mifflin-St Jeor 기초대사량
  function bmr(u) {
    const base = 10 * u.weight + 6.25 * u.height - 5 * u.age;
    return Math.round(base + (u.gender === 'F' ? -161 : 5));
  }
  function bmi(u) {
    const m = u.height / 100;
    return U.round1(u.weight / (m * m));
  }
  function targets(u) {
    const goal = GOALS[u.goal] || GOALS.keep;
    const tdee = bmr(u) * (Number(u.activity) || 1.375);
    const kcal = Math.round((tdee * goal.kcal) / 10) * 10;
    const m = goal.macro;
    return {
      kcal,
      bmr: bmr(u),
      tdee: Math.round(tdee),
      macro: m,
      grams: {
        c: Math.round((kcal * m.c) / 100 / 4),
        p: Math.round((kcal * m.p) / 100 / 4),
        f: Math.round((kcal * m.f) / 100 / 9),
      },
      goal,
    };
  }

  return {
    ACTIVITY, GOALS, ID_RULE,
    validate, add, getUser, list, update, remove, login, logout, current,
    follow, unfollow, isFollowing, following, followers,
    bmr, bmi, targets,
    _repo: repo,
  };
})();
