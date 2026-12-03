/**
 * 챌린지 (F312 정보 관리, F313 사용자 참여·달성도)
 * 파일: db/challenges.json  { "challenges": [ Challenge, ... ] }
 *
 * Challenge: { id, title, description, type, goal, current, startDate, endDate, status, participants,
 *              members?, ownerId?, imageUrl? }
 *   type        protein | calories | carbs | fat | meals
 *   goal        목표 값 (protein: 하루 g 이상 / calories·carbs·fat: 하루 이하 / meals: 기간 동안 끼니 수)
 *   status      active | upcoming | ended
 *   participants 참여자 수 (파일 형식 그대로 숫자). 웹에서 참여한 회원은 members 에 아이디를 남긴다.
 *
 * 달성도는 참여한 회원의 식단 기록(diet-data.json)으로 자동 계산한다.
 *   - 하루 목표형: 기간 중 식단을 기록했고 조건을 만족한 날 수 / 기간 일수
 *   - meals: 기간 중 기록한 끼니 수 / goal
 */
const ChallengeService = (() => {
  const repo = Repo('nn.challenges');

  const TYPES = {
    protein: { label: '단백질', unit: 'g', field: 'protein', rule: 'gte', desc: (g) => `하루 단백질 ${g}g 이상` },
    calories: { label: '칼로리', unit: 'kcal', field: 'calories', rule: 'lte', desc: (g) => `하루 ${U.num(g)}kcal 이하` },
    carbs: { label: '탄수화물', unit: 'g', field: 'carbs', rule: 'lte', desc: (g) => `하루 탄수화물 ${g}g 이하` },
    fat: { label: '지방', unit: 'g', field: 'fat', rule: 'lte', desc: (g) => `하루 지방 ${g}g 이하` },
    meals: { label: '식사 기록', unit: '끼', field: null, rule: 'count', desc: (g) => `기간 동안 ${g}끼 기록` },
  };
  const STATUS_LABEL = { upcoming: '시작 전', active: '진행 중', ended: '종료' };

  function validate(c) {
    const e = {};
    if (!c.title || !c.title.trim()) e.title = '챌린지 이름을 입력해주세요.';
    else if (c.title.trim().length > 30) e.title = '이름은 30자까지 쓸 수 있습니다.';
    if (!c.description || c.description.trim().length < 5) e.description = '설명을 5자 이상 써주세요.';
    if (!TYPES[c.type]) e.type = '종류를 골라주세요.';
    if (!(Number(c.goal) > 0)) e.goal = '목표 값을 0보다 크게 입력해주세요.';
    else if (Number(c.goal) > 10000) e.goal = '목표 값이 너무 큽니다.';
    if (!c.startDate) e.startDate = '시작일을 골라주세요.';
    if (!c.endDate) e.endDate = '종료일을 골라주세요.';
    if (c.startDate && c.endDate) {
      if (c.endDate < c.startDate) e.endDate = '종료일이 시작일보다 빠릅니다.';
      else if (U.daysBetween(c.startDate, c.endDate) > 100) e.endDate = '기간은 100일까지 정할 수 있습니다.';
    }
    return e;
  }

  function create(c, ownerId) {
    const errors = validate(c);
    if (Object.keys(errors).length) return { ok: false, errors };
    const ch = {
      id: repo.nextId(),
      title: c.title.trim(),
      description: c.description.trim(),
      type: c.type,
      goal: Number(c.goal),
      current: 0,
      startDate: c.startDate,
      endDate: c.endDate,
      status: c.startDate > U.today() ? 'upcoming' : 'active',
      participants: 1,
      members: [ownerId],
      ownerId,
    };
    if (c.imageUrl) ch.imageUrl = c.imageUrl;
    repo.save(ch);
    return { ok: true, challenge: ch };
  }

  function get(id) { return repo.get(Number(id)); }

  // 진행 중 → 시작 전 → 종료 순, 같은 상태면 최근 시작한 것부터
  function list() {
    const order = { active: 0, upcoming: 1, ended: 2 };
    return repo.all().sort((a, b) => (order[status(a)] - order[status(b)]) || b.startDate.localeCompare(a.startDate) || b.id - a.id);
  }

  function remove(id, userId) {
    const ch = get(id);
    if (!ch || !ch.ownerId || ch.ownerId !== userId) return false;
    return repo.remove(ch.id);
  }

  // 파일의 status 를 그대로 쓴다. 값이 없을 때만 날짜로 정한다.
  function status(ch, today = U.today()) {
    if (STATUS_LABEL[ch.status]) return ch.status;
    if (today < ch.startDate) return 'upcoming';
    if (today > ch.endDate) return 'ended';
    return 'active';
  }

  function goalText(ch) {
    const t = TYPES[ch.type];
    return t ? t.desc(ch.goal) : `목표 ${ch.goal}`;
  }

  function isJoined(ch, userId) { return !!userId && (ch.members || []).includes(userId); }

  function join(id, userId) {
    const ch = get(id);
    if (!ch || status(ch) === 'ended' || isJoined(ch, userId)) return false;
    ch.members = [...(ch.members || []), userId];
    ch.participants = (Number(ch.participants) || 0) + 1;
    repo.save(ch);
    return true;
  }

  function leave(id, userId) {
    const ch = get(id);
    if (!ch || !isJoined(ch, userId) || ch.ownerId === userId) return false;
    ch.members = ch.members.filter((u) => u !== userId);
    ch.participants = Math.max(0, (Number(ch.participants) || 1) - 1);
    repo.save(ch);
    return true;
  }

  function days(ch) {
    const out = [];
    for (let d = ch.startDate; d <= ch.endDate; d = U.addDays(d, 1)) out.push(d);
    return out;
  }

  /** 식단 기록으로 계산한 달성도 */
  function progress(ch, userId) {
    const t = TYPES[ch.type];
    const today = U.today();
    if (!t) return { done: 0, total: 1, pct: 0, days: [] };

    if (t.rule === 'count') {
      const meals = DietService.getDiets(userId).filter((d) => d.date >= ch.startDate && d.date <= ch.endDate);
      const done = meals.length;
      return { done, total: ch.goal, pct: Math.min(100, Math.round((done / ch.goal) * 100)), days: [], unit: '끼' };
    }

    const list = days(ch).map((date) => {
      const recorded = DietService.byDate(userId, date).length > 0;
      const value = Math.round(DietService.dayTotals(userId, date)[t.field] * 10) / 10;
      const ok = recorded && (t.rule === 'gte' ? value >= ch.goal : value <= ch.goal);
      return { date, value, recorded, ok, future: date > today };
    });
    const done = list.filter((d) => d.ok).length;
    return { done, total: list.length, pct: Math.round((done / list.length) * 100), days: list, unit: '일' };
  }

  // 오늘 값 (대시보드용)
  function todayValue(ch, userId) {
    const t = TYPES[ch.type];
    if (!t || !t.field) return null;
    return Math.round(DietService.dayTotals(userId, U.today())[t.field]);
  }

  function joinedBy(userId) { return list().filter((ch) => isJoined(ch, userId)); }

  return {
    TYPES, STATUS_LABEL,
    validate, create, get, list, remove, status, goalText, days, isJoined, join, leave,
    progress, todayValue, joinedBy,
    _repo: repo,
  };
})();
