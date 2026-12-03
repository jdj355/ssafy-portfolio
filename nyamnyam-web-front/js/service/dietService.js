/**
 * 식단 관리 (자바 DietManager / DietManagerImpl 을 옮긴 것)
 *   add / getDiets / getDiet / updateDiet / deleteDiet / getNextId / recommendDiet
 * + 식단 분석 점수 (F305)
 *
 * 파일: db/diet-data.json 의 "meals" 목록
 * Diet  : { id, userId, date, type, foods: Food[], memo?, createdAt?, updatedAt? }
 * Food  : { name, calories, protein, carbs, fat, amount?, sodium?, sugar?, weight? }
 *         ← 영양값은 1인분 기준, amount: 인분(0.5 단위, 없으면 1)
 */
const DietService = (() => {
  const repo = Repo('nn.diets');
  const MEALS = ['아침', '점심', '저녁', '간식'];
  // 하루 권장 칼로리 중 끼니별 몫
  const SHARE = { 아침: 0.25, 점심: 0.35, 저녁: 0.3, 간식: 0.1 };

  function normalizeFood(f) {
    const food = {
      name: String(f.name || '').trim(),
      calories: U.round1(f.calories),
      protein: U.round1(f.protein),
      carbs: U.round1(f.carbs),
      fat: U.round1(f.fat),
      amount: Number(f.amount) > 0 ? Number(f.amount) : 1,
    };
    // 음식 DB에서 고른 음식만 가지고 있는 값 (있을 때만 저장)
    if (f.sodium !== undefined && f.sodium !== null) food.sodium = Math.round(Number(f.sodium) || 0);
    if (f.sugar !== undefined && f.sugar !== null) food.sugar = U.round1(f.sugar);
    if (f.weight) food.weight = Number(f.weight);
    return food;
  }

  function validate(d) {
    const e = {};
    if (!d.date || !/^\d{4}-\d{2}-\d{2}$/.test(d.date)) e.date = '날짜를 선택해주세요.';
    else if (d.date > U.today()) e.date = '미래 날짜에는 기록할 수 없습니다.';
    if (!MEALS.includes(d.type)) e.type = '끼니를 선택해주세요.';
    if (!d.foods || d.foods.length === 0) e.foods = '음식을 한 가지 이상 추가해주세요.';
    else if (d.foods.some((f) => !String(f.name || '').trim())) e.foods = '이름이 빈 음식이 있습니다.';
    else if (d.foods.some((f) => [f.calories, f.protein, f.carbs, f.fat].some((v) => !(Number(v) >= 0)))) {
      e.foods = '영양 성분은 0 이상의 숫자여야 합니다.';
    }
    if (d.memo && d.memo.length > 200) e.memo = '메모는 200자까지 쓸 수 있습니다.';
    return e;
  }

  function getNextId() { return repo.nextId(); }

  function add(d) {
    const errors = validate(d);
    if (Object.keys(errors).length) return { ok: false, errors };
    const diet = {
      id: getNextId(),
      userId: d.userId,
      date: d.date,
      type: d.type,
      memo: (d.memo || '').trim(),
      foods: d.foods.map(normalizeFood),
      createdAt: new Date().toISOString(),
      updatedAt: null,
    };
    repo.save(diet);
    return { ok: true, diet };
  }

  // 파일의 식사에는 amount·memo 가 없을 수 있다 → 화면에서 쓰기 전에 기본값을 채운다
  function withDefaults(d) {
    if (!d) return d;
    d.memo = d.memo || '';
    d.foods = (d.foods || []).map((f) => ({ ...f, amount: Number(f.amount) > 0 ? Number(f.amount) : 1 }));
    return d;
  }

  function sortDiets(list) {
    return list.sort((a, b) => b.date.localeCompare(a.date) || MEALS.indexOf(a.type) - MEALS.indexOf(b.type));
  }

  function getDiets(userId) {
    return sortDiets(repo.all().filter((d) => !userId || d.userId === userId).map(withDefaults));
  }

  function getDiet(id) { return withDefaults(repo.get(Number(id))); }

  function updateDiet(d) {
    const saved = getDiet(d.id);
    if (!saved) return { ok: false, errors: { _: `${d.id}번 식단을 찾을 수 없습니다.` } };
    const errors = validate(d);
    if (Object.keys(errors).length) return { ok: false, errors };
    const diet = {
      ...saved,
      date: d.date,
      type: d.type,
      memo: (d.memo || '').trim(),
      foods: d.foods.map(normalizeFood),
      updatedAt: new Date().toISOString(),
    };
    repo.save(diet);
    return { ok: true, diet };
  }

  function deleteDiet(id) { return repo.remove(Number(id)); }

  function deleteByUser(userId) {
    getDiets(userId).forEach((d) => repo.remove(d.id));
  }

  // ---- 합계 ----
  function totals(foods) {
    return (foods || []).reduce((s, f) => {
      const a = Number(f.amount) || 1;
      s.calories += (Number(f.calories) || 0) * a;
      s.protein += (Number(f.protein) || 0) * a;
      s.carbs += (Number(f.carbs) || 0) * a;
      s.fat += (Number(f.fat) || 0) * a;
      if (f.sodium !== undefined) { s.sodium += (Number(f.sodium) || 0) * a; s.sodiumKnown = true; }
      return s;
    }, { calories: 0, protein: 0, carbs: 0, fat: 0, sodium: 0, sodiumKnown: false });
  }

  function byDate(userId, date) {
    return getDiets(userId).filter((d) => d.date === date)
      .sort((a, b) => MEALS.indexOf(a.type) - MEALS.indexOf(b.type));
  }

  function dayTotals(userId, date) {
    return totals(byDate(userId, date).flatMap((d) => d.foods));
  }

  // 에너지 기준 탄·단·지 비율(%)
  function ratio(sum) {
    const e = { c: sum.carbs * 4, p: sum.protein * 4, f: sum.fat * 9 };
    const total = e.c + e.p + e.f;
    if (!total) return { c: 0, p: 0, f: 0 };
    return { c: (e.c / total) * 100, p: (e.p / total) * 100, f: (e.f / total) * 100 };
  }

  function grade(score) {
    if (score >= 85) return '균형 좋음';
    if (score >= 70) return '무난함';
    if (score >= 50) return '조정 필요';
    return '다시 짜보기';
  }

  /**
   * F305 식단 분석
   * 100점 = 칼로리 40점 + 탄·단·지 비율 60점(각 20점)
   *  - 칼로리: 끼니 기준량에서 50% 벗어나면 0점
   *  - 비율 : 목표 비율과 20%p 차이 나면 0점
   */
  function analyze(foods, type, user) {
    const t = UserService.targets(user);
    const mealKcal = Math.round(t.kcal * (SHARE[type] ?? 0.3));
    const sum = totals(foods);
    const r = ratio(sum);

    const dev = Math.abs(sum.calories - mealKcal) / mealKcal;
    const kcalScore = 40 * Math.max(0, 1 - dev / 0.5);
    const macroScores = {};
    ['c', 'p', 'f'].forEach((k) => {
      macroScores[k] = 20 * Math.max(0, 1 - Math.abs(r[k] - t.macro[k]) / 20);
    });
    const score = Math.round(kcalScore + macroScores.c + macroScores.p + macroScores.f);

    const notes = [];
    const diff = Math.round(sum.calories - mealKcal);
    if (sum.calories > mealKcal * 1.15) {
      notes.push(`${type} 기준량(${U.num(mealKcal)}kcal)보다 ${U.num(diff)}kcal 많이 먹었습니다. 다음 끼니에서 덜어내면 하루 합계를 맞출 수 있어요.`);
    } else if (sum.calories < mealKcal * 0.7 && foods.length) {
      notes.push(`${type} 기준량(${U.num(mealKcal)}kcal)보다 ${U.num(-diff)}kcal 적습니다. 너무 적게 먹으면 다음 끼니에 과식하기 쉬워요.`);
    }

    if (r.p < t.macro.p - 5) {
      const room = Math.max(120, mealKcal - sum.calories);
      const f = FoodService.bestProtein(room);
      const tip = f ? ` ${FoodService.label(f)}${f.weight ? `(${f.weight}${f.unit || 'g'})` : ''}을(를) 곁들이면 단백질 ${U.num(f.protein, 1)}g이 늘어납니다.` : '';
      notes.push(`단백질 비율이 ${Math.round(r.p)}%로 목표(${t.macro.p}%)보다 낮습니다.${tip}`);
    }
    if (r.c > t.macro.c + 8) {
      notes.push(`탄수화물 비율이 ${Math.round(r.c)}%로 높은 편입니다. 밥이나 면을 2/3 정도로 줄여보세요.`);
    }
    if (r.f > t.macro.f + 8) {
      notes.push(`지방 비율이 ${Math.round(r.f)}%입니다. 튀김·볶음 대신 구이나 찜을 고르면 쉽게 내려갑니다.`);
    }
    if (r.c < t.macro.c - 10) {
      notes.push(`탄수화물 비율이 ${Math.round(r.c)}%로 목표(${t.macro.c}%)보다 낮습니다. 너무 줄이면 오후에 기운이 빠질 수 있으니 잡곡밥 반 공기 정도는 괜찮아요.`);
    }
    if (r.p > t.macro.p + 10) {
      notes.push(`단백질 비율이 ${Math.round(r.p)}%로 목표보다 높습니다. 나쁜 건 아니지만 한 끼에 몰기보다 다른 끼니에 나눠 먹는 편이 흡수에 좋습니다.`);
    }
    if (r.f < t.macro.f - 10) {
      notes.push(`지방 비율이 ${Math.round(r.f)}%로 낮습니다. 견과류 한 줌이나 달걀 하나를 곁들이면 포만감이 오래갑니다.`);
    }

    const diseases = (user.diseaseList || []).join(' ');
    if (/당뇨|혈당/.test(diseases) && r.c > 50) {
      notes.push('당뇨 관리 중이라면 이 끼니의 탄수화물 비중은 높습니다. 잡곡밥으로 바꾸고 채소 반찬을 먼저 드세요.');
    }
    // 나트륨: 하루 목표 2,000mg (WHO 권고). 2023 국민건강통계 19세 이상 평균은 3,240mg
    const sodiumLimit = Math.round(2000 * (SHARE[type] ?? 0.3));
    if (sum.sodiumKnown && sum.sodium > sodiumLimit * 1.3) {
      notes.push(`나트륨이 ${U.num(sum.sodium)}mg으로 이 끼니 몫(${U.num(sodiumLimit)}mg)을 넘었습니다.${/고혈압|혈압/.test(diseases) ? ' 혈압 관리 중이라면 국물과 양념을 줄여 주세요.' : ''}`);
    } else if (/고혈압|혈압/.test(diseases) && foods.some((f) => /국|찌개|탕|라면|면|짬뽕/.test(f.name))) {
      notes.push('국물 요리가 있습니다. 혈압 관리 중이라면 국물은 반 이상 남기는 걸 권합니다.');
    }

    if (!notes.length && foods.length) {
      notes.push(score >= 80
        ? '칼로리와 비율 모두 목표에 가깝습니다. 이 구성을 기억해 두세요.'
        : '크게 벗어난 항목은 없지만 칼로리와 비율이 조금씩 어긋나 있습니다. 항목별 점수에서 깎인 부분을 확인해 보세요.');
    }

    return {
      score,
      grade: grade(score),
      mealKcal,
      sum,
      ratio: r,
      target: t.macro,
      parts: {
        kcal: Math.round(kcalScore),
        c: Math.round(macroScores.c),
        p: Math.round(macroScores.p),
        f: Math.round(macroScores.f),
      },
      notes,
    };
  }

  /**
   * 목표 영양소 기반 식단 추천 (그리디)
   * 자바 버전 recommendDiet 를 옮기면서 정렬 비교식을 바로잡았다.
   *   기존: a.getCalories() / a.getCalories(), b.getProtein() / b.getProtein()  → 항상 1, 정렬 안 됨
   *   수정: 단백질 / 칼로리 (효율비) 내림차순
   */
  function recommendDiet(targetCal, targetProtein, maxCount, { exclude = [] } = {}) {
    const skip = new Set(exclude);
    const candidates = FoodService.all().filter((f) => f.calories > 0 && !skip.has(f.group));

    candidates.sort((a, b) => b.protein / b.calories - a.protein / a.calories);

    const picked = [];
    let sumCal = 0;
    let sumProtein = 0;
    for (const f of candidates) {
      if (picked.length >= maxCount) break;
      if (sumCal + f.calories <= targetCal) {
        picked.push(f);
        sumCal += f.calories;
        sumProtein += f.protein;
      }
      if (sumProtein >= targetProtein) break;
    }

    return {
      foods: picked,
      calories: sumCal,
      protein: sumProtein,
      achieved: sumProtein >= targetProtein,
      scanned: candidates.length,
    };
  }

  return {
    MEALS, SHARE,
    validate, add, getDiets, getDiet, updateDiet, deleteDiet, deleteByUser, getNextId,
    totals, byDate, dayTotals, ratio, analyze, recommendDiet,
    _repo: repo,
  };
})();
