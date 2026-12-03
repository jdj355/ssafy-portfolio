/**
 * 음식 데이터 (자바의 DietManagerImpl.loadFoods 부분)
 * 원본: db/foods.json ← 20241227_음식DB.xlsx (14,751건, 100g 기준) 을 tools/convert_food_db.py 로 변환
 * 앱 안에서는 DB.ready() 때 1회 제공량(식품중량) 기준 '1인분' 값으로 바꿔 둔다.
 *   { name, calories, protein, carbs, fat, sugar, sodium, group, maker, weight, unit, partial }
 */
const FoodService = (() => {
  // 음식 목록은 db/foods.json 에서 DB.ready() 때 읽어 둔다
  function all() { return DB.getFoods(); }

  function find(name) { return all().find((f) => f.name === name) || null; }

  // 검색용 이름: 공백과 '_' 를 뺀다 ("국밥_순대국밥" → "국밥순대국밥")
  const key = (s) => String(s).replace(/[\s_]+/g, '');

  /**
   * 이름이 같은 음식 > 앞부분이 같은 음식 > 포함하는 음식 순서.
   * 같은 순위 안에서는 이름이 짧은(대표적인) 음식을 먼저 보여준다.
   */
  function search(query, limit = 8) {
    const q = key(query.trim());
    if (!q) return [];
    const exact = [];
    const starts = [];
    const contains = [];
    for (const f of all()) {
      const n = key(f.name);
      if (n === q) exact.push(f);
      else if (n.startsWith(q)) starts.push(f);
      else if (n.includes(q) || (f.maker && key(f.maker).includes(q))) contains.push(f);
    }
    const byLen = (a, b) => a.name.length - b.name.length;
    // 음식 DB에는 이름·업체·영양값이 똑같은 줄이 여러 개 있어서(출처만 다름) 한 번만 보여준다
    const seen = new Set();
    return [...exact, ...starts.sort(byLen), ...contains.sort(byLen)]
      .filter((f) => {
        const id = `${f.name}|${f.maker}|${f.calories}|${f.weight}`;
        if (seen.has(id)) return false;
        seen.add(id);
        return true;
      })
      .slice(0, limit);
  }

  // 화면에 보여줄 이름: "국밥_순대국밥" → "국밥 · 순대국밥"
  function label(f) { return String(f.name).replace(/_/g, ' · '); }

  // 남은 칼로리 안에서 단백질 효율이 가장 좋은 음식 (분석 코멘트용)
  function bestProtein(maxKcal = 250, exclude = ['음료 및 차류', '장류, 양념류', '젓갈류']) {
    return all()
      .filter((f) => f.calories >= 50 && f.calories <= maxKcal && !f.partial && !exclude.includes(f.group))
      .sort((a, b) => b.protein / b.calories - a.protein / a.calories)[0] || null;
  }

  // ---- CSV 불러오기 ----
  function parseCsv(text) {
    const rows = [];
    let row = [];
    let cell = '';
    let quoted = false;
    for (let i = 0; i < text.length; i += 1) {
      const c = text[i];
      if (quoted) {
        if (c === '"' && text[i + 1] === '"') { cell += '"'; i += 1; }
        else if (c === '"') quoted = false;
        else cell += c;
      } else if (c === '"') quoted = true;
      else if (c === ',') { row.push(cell); cell = ''; }
      else if (c === '\n' || c === '\r') {
        if (c === '\r' && text[i + 1] === '\n') i += 1;
        row.push(cell); rows.push(row); row = []; cell = '';
      } else cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows.filter((r) => r.some((v) => v.trim() !== ''));
  }

  /** 식약처 음식 DB(CSV) → foods.json 형식으로 바꿔 저장. 저장된 곳('file' | 'local')을 돌려준다 */
  async function importCsv(text) {
    const rows = parseCsv(text.replace(/^﻿/, ''));
    if (rows.length < 2) throw new Error('데이터가 없는 파일입니다.');
    const header = rows[0].map((h) => h.trim());
    const col = (...patterns) => header.findIndex((h) => patterns.some((p) => p.test(h)));

    const iName = col(/^식품명/, /음식명/, /^name$/i, /food/i);
    const iKcal = col(/에너지/, /열량/, /kcal/i, /calor/i);
    const iPro = col(/^단백질/, /protein/i);
    const iFat = col(/^지방/, /^fat/i);
    const iCarb = col(/^탄수화물/, /carb/i);
    const iGroup = col(/식품대분류명/, /식품대분류/, /분류/, /group/i, /category/i);
    const iSugar = col(/^당류/, /sugar/i);
    const iSodium = col(/^나트륨/, /sodium/i);
    const iWeight = col(/^식품중량/, /weight/i);
    const iMaker = col(/^업체명/, /maker/i);
    const iBase = col(/영양성분함량기준량/);

    if ([iName, iKcal, iPro, iFat, iCarb].some((i) => i < 0)) {
      throw new Error('식품명·에너지·단백질·지방·탄수화물 열을 찾지 못했습니다.');
    }

    // 빈 칸은 null 로 남긴다 (tools/convert_food_db.py 와 같은 형식)
    const val = (r, i) => {
      if (i < 0) return null;
      const t = String(r[i] ?? '').replace(/,/g, '').trim();
      const n = parseFloat(t);
      return Number.isFinite(n) ? n : null;
    };
    const list = rows.slice(1)
      .map((r) => {
        const maker = iMaker >= 0 ? (r[iMaker] || '').trim() : '';
        return {
          name: (r[iName] || '').trim(),
          calories: val(r, iKcal),
          protein: val(r, iPro),
          carbs: val(r, iCarb),
          fat: val(r, iFat),
          sugar: val(r, iSugar),
          sodium: val(r, iSodium),
          group: iGroup >= 0 ? (r[iGroup] || '').trim() : '',
          base: iBase >= 0 ? (r[iBase] || '100g').replace('당', '').trim() : '100g',
          weight: val(r, iWeight),
          ...(maker && maker !== '해당없음' ? { maker } : {}),
        };
      })
      .filter((f) => f.name);

    const where = await DB.saveFoods(list); // 폴더 미연결 + 용량 초과 시 QuotaExceededError
    return { count: list.length, where };
  }

  function groups() { return [...new Set(all().map((f) => f.group).filter(Boolean))]; }

  return { all, find, search, label, bestProtein, importCsv, groups };
})();
