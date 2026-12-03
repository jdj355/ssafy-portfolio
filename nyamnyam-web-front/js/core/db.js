/**
 * JSON 파일 저장소 (자바 버전 fileInput / fileOutput 의 웹 버전)
 *
 *  db/userData.json      회원       [ User, ... ]
 *  db/diet-data.json     식단       { "meals": [...], "nutritionGoals": {...}, "weeklyStats": {...} }
 *  db/community.json     게시판     { "posts": [ { ..., "comments": [...] } ] }
 *  db/challenges.json    챌린지     { "challenges": [...] }
 *  db/foods.json         음식 DB    [ Food, ... ]   ← 20241227_음식DB.xlsx 변환 (tools/convert_food_db.py)
 *  db/health-stats.json  2023 국민건강통계 영양소 섭취 (읽기 전용, tools/convert_health_stats.py)
 *
 * 묶음 형식 파일({ "meals": [...] })은 목록만 해시맵으로 바꾸고,
 * 나머지 키(nutritionGoals, weeklyStats 등)는 그대로 두었다가 저장할 때 같이 쓴다.
 *
 * [읽기] 처음 열 때 db/*.json 을 읽어 { id: 객체 } 해시맵으로 바꾼다. (자바: List → HashMap)
 * [쓰기] 브라우저는 보안상 아무 파일에나 쓸 수 없으므로,
 *        사용자가 db 폴더를 한 번 연결하면(File System Access API, Chrome·Edge)
 *        등록·수정·삭제 때마다 해당 JSON 파일을 다시 쓴다. (자바: add() 안에서 fileOutput())
 *        연결 전에는 LocalStorage 에 임시로 들고 있다가, 연결하거나 내려받을 때 파일로 옮긴다.
 *        페이지를 옮겨 다녀도 데이터가 이어지도록 LocalStorage 는 작업용 사본으로 항상 쓴다.
 */
const DB = (() => {
  const TABLES = {
    'nn.users': { file: 'userData.json', id: 'userId', list: null },
    'nn.diets': { file: 'diet-data.json', id: 'id', list: 'meals' },
    'nn.posts': { file: 'community.json', id: 'id', list: 'posts' },
    'nn.challenges': { file: 'challenges.json', id: 'id', list: 'challenges' },
  };
  const FOOD_FILE = 'foods.json';
  const STATS_FILE = 'health-stats.json';
  const metaKey = (key) => `${key}.meta`; // 묶음 파일의 나머지 키 보관
  const FOOD_KEY = 'nn.foods';      // CSV로 불러온 음식 (폴더 연결 전 임시 보관)
  const LOADED_KEY = 'nn.loaded';   // 파일에서 불러온 시각
  const DIRTY_KEY = 'nn.dirty';     // 아직 파일에 못 쓴 표 목록
  const VERSION_KEY = 'nn.version';
  const DATA_VERSION = 2;           // 파일 형식이 바뀌면 올린다 → 브라우저 사본을 버리고 다시 읽음

  let dir = null;          // 연결된 db 폴더
  let waiting = null;      // 권한을 다시 받아야 하는 폴더
  let foods = [];
  let stats = null;
  const listeners = [];

  // ---------- 폴더 핸들 보관 (IndexedDB) ----------
  function idb(mode, fn) {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open('nn-fs', 1);
      open.onupgradeneeded = () => open.result.createObjectStore('h');
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const tx = open.result.transaction('h', mode);
        const req = fn(tx.objectStore('h'));
        tx.oncomplete = () => resolve(req && req.result);
        tx.onerror = () => reject(tx.error);
      };
    });
  }
  const saveHandle = (h) => idb('readwrite', (s) => s.put(h, 'dir')).catch(() => {});
  const loadHandle = () => idb('readonly', (s) => s.get('dir')).catch(() => null);
  const dropHandle = () => idb('readwrite', (s) => s.delete('dir')).catch(() => {});

  // ---------- 상태 ----------
  function supported() { return typeof window.showDirectoryPicker === 'function'; }
  function status() {
    if (dir) return 'file';
    if (waiting) return 'permission';
    return supported() ? 'local' : 'unsupported';
  }
  function folderName() { return (dir || waiting || {}).name || ''; }
  function onChange(fn) { listeners.push(fn); }
  function emit() { listeners.forEach((fn) => fn(status())); }

  function dirty() { return Store.read(DIRTY_KEY, []); }
  function markDirty(key) {
    const d = dirty();
    if (!d.includes(key)) { Store.write(DIRTY_KEY, [...d, key]); emit(); }
  }
  function clearDirty(key) {
    if (!dirty().includes(key)) return;
    Store.write(DIRTY_KEY, dirty().filter((k) => k !== key));
    emit();
  }

  // ---------- 읽기 ----------
  async function readText(name) {
    if (dir) {
      try {
        const fh = await dir.getFileHandle(name);
        return (await fh.getFile()).text();
      } catch (e) {
        if (e.name !== 'NotFoundError') throw e;
        // 연결한 폴더에 없는 파일(foods.json 등)은 사이트의 db/ 에서 읽는다
      }
    }
    let res;
    try {
      res = await fetch(`db/${name}`, { cache: 'no-store' });
    } catch (e) {
      throw new Error(`db/${name} 을(를) 읽지 못했습니다. 파일을 더블클릭해서(file://) 열면 브라우저가 JSON 읽기를 막습니다.`);
    }
    if (!res.ok) throw new Error(`db/${name} 파일을 찾지 못했습니다. (${res.status})`);
    return res.text();
  }
  async function readJson(name) {
    const text = await readText(name);
    try { return JSON.parse(text); } catch (e) { throw new Error(`db/${name} 의 JSON 형식이 올바르지 않습니다.`); }
  }

  // 리스트 → 해시맵 (자바: for (Diet d : loadedList) dietMap.put(d.getId(), d))
  function toMap(list, idField) {
    const map = {};
    (Array.isArray(list) ? list : []).forEach((o) => { map[o[idField]] = o; });
    return map;
  }

  async function loadTables({ onlyMissing = false } = {}) {
    for (const [key, t] of Object.entries(TABLES)) {
      let list;
      try {
        list = await readJson(t.file);
      } catch (e) {
        if (onlyMissing) { markDirty(key); continue; } // 폴더에 파일이 없으면 지금 데이터로 새로 만든다
        throw e;
      }
      // { "meals": [...], 다른 키... } → 목록과 나머지로 나눠 둔다
      let items = list;
      if (t.list) {
        items = (list && list[t.list]) || [];
        const meta = { ...(list || {}) };
        delete meta[t.list];
        Store.write(metaKey(key), meta);
      }
      Store.write(key, toMap(items, t.id));
      clearDirty(key);
    }
    Store.write(LOADED_KEY, new Date().toISOString());
  }

  // 빈 값이나 이상한 값은 0 (자바 safeGson 어댑터와 같은 규칙)
  function num(v) {
    const n = parseFloat(String(v ?? '').replace(/,/g, ''));
    return Number.isFinite(n) ? n : 0;
  }
  /**
   * 음식 DB 한 줄 → 앱에서 쓰는 '1인분' 음식
   * 음식 DB는 100g(ml) 기준 값이고 weight(식품중량)가 1회 제공량이므로 1인분 = weight 로 환산한다.
   * weight 가 없거나 1kg(1L)을 넘는 포장 단위면 100g(ml)을 1인분으로 본다.
   */
  function normalizeFood(f) {
    const w = Number(f.weight);
    const serving = w > 0 && w <= 1000 ? w : 100;
    const k = f.base ? serving / 100 : 1; // base 가 없으면 이미 1인분 값 (예전 형식)
    const partial = [f.calories, f.protein, f.carbs, f.fat].some((v) => v === null || v === undefined || v === '');
    const r1 = (v) => Math.round(num(v) * k * 10) / 10;
    return {
      name: String(f.name || '').trim(),
      calories: Math.round(num(f.calories) * k),
      protein: r1(f.protein), carbs: r1(f.carbs), fat: r1(f.fat),
      sugar: r1(f.sugar), sodium: Math.round(num(f.sodium) * k),
      group: f.group || '',
      maker: f.maker || '',
      weight: f.base ? Math.round(serving) : (f.weight || null),
      unit: String(f.base || 'g').includes('ml') ? 'ml' : 'g',
      partial,
      code: f.code || '',
    };
  }
  async function loadFoods() {
    const local = Store.read(FOOD_KEY, null);
    if (local) return local.map(normalizeFood);
    const list = await readJson(FOOD_FILE);
    return (Array.isArray(list) ? list : []).map(normalizeFood).filter((f) => f.name);
  }
  async function loadStats() {
    try { return await readJson(STATS_FILE); } catch (e) { return null; } // 없어도 앱은 동작
  }

  // ---------- 쓰기 ----------
  async function writeJson(name, data) {
    const fh = await dir.getFileHandle(name, { create: true });
    const w = await fh.createWritable(); // 임시 파일에 쓰고 close() 때 교체 → 중간에 끊겨도 파일이 깨지지 않음
    await w.write(`${JSON.stringify(data, null, 2)}\n`);
    await w.close();
  }

  // 해시맵 → 파일 형식 (묶음 파일이면 나머지 키와 다시 합친다)
  function serialize(key) {
    const t = TABLES[key];
    const items = Object.values(Store.read(key, {}));
    if (!t.list) return items;
    return { [t.list]: items, ...Store.read(metaKey(key), {}) };
  }

  const writing = {};
  /** Repo.save / remove 뒤에 호출된다. 폴더가 연결돼 있으면 바로 파일에 쓴다. */
  function persist(key) {
    if (!TABLES[key]) return Promise.resolve();
    markDirty(key);
    if (!dir) return Promise.resolve();
    // 같은 표를 연달아 저장하면 마지막 상태만 쓰도록 이어 붙인다
    writing[key] = (writing[key] || Promise.resolve()).then(async () => {
      try {
        await writeJson(TABLES[key].file, serialize(key));
        clearDirty(key);
      } catch (e) {
        console.error(e);
        if (window.UI) UI.toast(`${TABLES[key].file} 저장에 실패했습니다. 폴더를 다시 연결해 주세요.`, 'error');
      }
    });
    return writing[key];
  }

  // 이전 페이지에서 못 쓴 표가 있으면 이어서 쓴다
  async function flushDirty() {
    if (!dir) return;
    await Promise.all(dirty().map((k) => persist(k)));
  }

  function flush() { return Promise.all(Object.values(writing)); }

  // ---------- 폴더 연결 ----------
  async function connect() {
    if (!supported()) throw new Error('이 브라우저는 폴더 저장을 지원하지 않습니다. Chrome이나 Edge를 사용하세요.');
    const handle = await window.showDirectoryPicker({ id: 'yumyum-db', mode: 'readwrite' });
    return useHandle(handle);
  }

  async function reconnect() {
    if (!waiting) return connect();
    const perm = await waiting.requestPermission({ mode: 'readwrite' });
    if (perm !== 'granted') throw new Error('폴더 쓰기 권한을 받지 못했습니다.');
    return useHandle(waiting, { known: true });
  }

  async function useHandle(handle, { known = false } = {}) {
    let hasData = true;
    try { await handle.getFileHandle(TABLES['nn.users'].file); } catch (e) { hasData = false; }

    dir = handle;
    waiting = null;
    await saveHandle(handle);

    let mode = 'load';
    if (!known && hasData && dirty().length) {
      // 연결 전에 브라우저에서만 바뀐 내용이 있으면 어느 쪽을 남길지 묻는다
      const keep = await UI.confirm(
        '연결 전에 이 브라우저에서 바꾼 내용이 있습니다.\n\n확인: 지금 내용을 폴더의 JSON 파일에 덮어씁니다.\n취소: 폴더의 JSON 파일을 불러옵니다.',
        { title: '어느 데이터를 남길까요?', okText: '지금 내용 저장' },
      );
      mode = keep ? 'save' : 'load';
    } else if (!hasData) {
      mode = 'save';
    }

    if (mode === 'save') {
      Object.keys(TABLES).forEach(markDirty);
      await flushDirty();
      if (Store.read(FOOD_KEY, null)) await saveFoods(Store.read(FOOD_KEY, null));
    } else {
      await loadTables({ onlyMissing: true });
      await flushDirty();
      foods = await loadFoods();
    }
    emit();
    return mode;
  }

  async function disconnect() {
    dir = null;
    waiting = null;
    await dropHandle();
    emit();
  }

  // ---------- 음식 ----------
  function getFoods() { return foods; }

  /** CSV로 불러온 음식을 저장. 폴더가 연결돼 있으면 foods.json 을 바꾼다. */
  async function saveFoods(list) {
    foods = list.map(normalizeFood);
    if (dir) {
      await writeJson(FOOD_FILE, list);
      Store.remove(FOOD_KEY);
      return 'file';
    }
    Store.write(FOOD_KEY, list); // 너무 크면 QuotaExceededError
    return 'local';
  }

  // ---------- 내려받기 / 다시 불러오기 ----------
  function download(name, data) {
    const blob = new Blob([`${JSON.stringify(data, null, 2)}\n`], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  async function downloadAll() {
    const files = Object.entries(TABLES).map(([key, t]) => [t.file, serialize(key)]);
    if (Store.read(FOOD_KEY, null)) files.push([FOOD_FILE, Store.read(FOOD_KEY, [])]);
    for (const [name, data] of files) {
      download(name, data);
      await new Promise((r) => setTimeout(r, 250)); // 여러 파일 연속 다운로드 차단 방지
    }
    return files.map(([n]) => n);
  }

  /** 브라우저 사본을 버리고 JSON 파일에서 다시 읽는다 */
  async function reload() {
    Store.remove(DIRTY_KEY);
    Store.remove(FOOD_KEY);
    await loadTables();
    foods = await loadFoods();
  }

  // ---------- 시작 ----------
  async function ready() {
    const handle = await loadHandle();
    if (handle) {
      try {
        const perm = await handle.queryPermission({ mode: 'readwrite' });
        if (perm === 'granted') dir = handle;
        else waiting = handle;
      } catch (e) { waiting = handle; }
    }
    if (Store.read(VERSION_KEY, 0) !== DATA_VERSION) {
      // 예전 형식의 사본(posts.json · comments.json 시절 등)은 버린다
      ['nn.comments', FOOD_KEY, DIRTY_KEY, LOADED_KEY].forEach((k) => Store.remove(k));
      Store.write(VERSION_KEY, DATA_VERSION);
    }
    if (!Store.read(LOADED_KEY, null)) await loadTables();
    await flushDirty();
    foods = await loadFoods();
    stats = await loadStats();
  }

  function getStats() { return stats; }

  return {
    TABLES, ready, persist, flush, status, folderName, onChange, dirty,
    connect, reconnect, disconnect, getFoods, getStats, saveFoods, downloadAll, reload, supported,
  };
})();
