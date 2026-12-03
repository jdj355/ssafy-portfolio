/**
 * 작업용 저장소 (LocalStorage)
 *
 * 원본 데이터는 db/*.json 파일이다. (js/core/db.js 참고)
 * 페이지를 옮겨 다녀도 데이터가 이어지도록, 불러온 데이터를 LocalStorage 에 해시맵으로 들고 있는다.
 *   - 키 하나(nn.diets)에 { "1": {...}, "2": {...} } 형태의 객체를 통째로 넣는다.
 *   - 단건 조회는 map[id] 로 바로 꺼내므로 평균 O(1) (자바의 dietMap.get(id) 와 동일)
 *   - 바뀔 때마다 DB.persist(key) 로 JSON 파일에 다시 쓴다. (자바의 fileOutput())
 *
 * 시크릿 창 등에서 LocalStorage 접근이 막히면 메모리 객체로 대신 동작한다.
 */
const Store = (() => {
  const memory = {};

  function read(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (e) {
      return key in memory ? memory[key] : fallback;
    }
  }

  function write(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) {
      if (e && e.name === 'QuotaExceededError') throw e;
      memory[key] = value;
    }
  }

  function remove(key) {
    try { localStorage.removeItem(key); } catch (e) { /* noop */ }
    delete memory[key];
  }

  return { read, write, remove };
})();

/**
 * 해시맵 형태의 저장소를 만들어 준다. (자바의 XxxManagerImpl 공통 부분)
 * @param {string} key     LocalStorage 키
 * @param {string} idField 기본키 필드명
 */
function Repo(key, idField = 'id') {
  return {
    map() { return Store.read(key, {}); },
    all() { return Object.values(this.map()); },
    get(id) { return this.map()[id] || null; },
    has(id) { return Object.prototype.hasOwnProperty.call(this.map(), id); },
    save(obj) {
      const m = this.map();
      m[obj[idField]] = obj;
      Store.write(key, m);
      DB.persist(key);
      return obj;
    },
    remove(id) {
      const m = this.map();
      if (!Object.prototype.hasOwnProperty.call(m, id)) return false;
      delete m[id];
      Store.write(key, m);
      DB.persist(key);
      return true;
    },
    // DietManagerImpl.getNextId() 와 같은 방식: 현재 최댓값 + 1
    nextId() {
      const ids = Object.keys(this.map()).map(Number).filter((n) => !Number.isNaN(n));
      return ids.length ? Math.max(...ids) + 1 : 1;
    },
    clear() { Store.remove(key); },
  };
}
