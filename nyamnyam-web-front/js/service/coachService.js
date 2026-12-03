/**
 * AI 코치 (F316 AI 식단 분석, F317 AI 운동 코칭)
 *
 * 두 단계로 동작한다.
 *  1) 기본: 브라우저 안에서 규칙 기반으로 리포트를 만든다. (API 키 없이도 동작)
 *  2) 선택: 같은 데이터를 프롬프트로 정리해 생성형 AI(Claude API)에 보내고 답을 받는다.
 */
const CoachService = (() => {
  // 운동별 MET (Compendium of Physical Activities 기준 근사값)
  const EXERCISES = [
    { name: '빠르게 걷기', met: 4.3, kind: 'cardio', low: true },
    { name: '실내 자전거(보통)', met: 6.8, kind: 'cardio', low: true },
    { name: '조깅', met: 7.0, kind: 'cardio' },
    { name: '수영(자유형, 보통)', met: 8.3, kind: 'cardio' },
    { name: '계단 오르기', met: 8.8, kind: 'cardio' },
    { name: '줄넘기', met: 11.8, kind: 'cardio' },
    { name: '맨몸 근력 운동', met: 5.0, kind: 'strength', low: true },
    { name: '웨이트 트레이닝', met: 6.0, kind: 'strength' },
    { name: '요가·스트레칭', met: 2.5, kind: 'flex', low: true },
  ];

  // 1분당 소모 칼로리 = MET × 3.5 × 체중(kg) / 200
  function kcalPerMin(met, weight) { return (met * 3.5 * weight) / 200; }

  function weekKcal(user, endDate) {
    const out = [];
    for (let i = 6; i >= 0; i -= 1) {
      const date = U.addDays(endDate, -i);
      const diets = DietService.byDate(user.userId, date);
      out.push({ date, kcal: Math.round(DietService.dayTotals(user.userId, date).calories), meals: diets.length });
    }
    return out;
  }

  // ---- 2023 국민건강통계 (db/health-stats.json) ----
  function ageGroup(age) {
    // 국민건강통계 연령 구분: 1-9, 10-18, 19-29, 30-39 … 60-69, 70+
    if (age < 10) return '1-9';
    if (age < 19) return '10-18';
    if (age < 30) return '19-29';
    if (age < 70) { const d = Math.floor(age / 10) * 10; return `${d}-${d + 9}`; }
    return '70+';
  }

  /** 같은 성별·연령대 한국인 1일 평균 섭취량과 비교 */
  function compareNational(user, sum) {
    const stats = DB.getStats();
    if (!stats) return null;
    const group = ageGroup(user.age);
    const sex = user.gender === 'F' ? 'F' : 'M';
    const rows = [
      ['calories', '에너지', sum.calories],
      ['protein', '단백질', sum.protein],
      ['carbs', '탄수화물', sum.carbs],
      ['fat', '지방', sum.fat],
    ];
    if (sum.sodiumKnown) rows.push(['sodium', '나트륨', sum.sodium]);
    return {
      label: `${sex === 'F' ? '여자' : '남자'} ${group.replace('-', '~')}세`,
      source: stats.source,
      rows: rows.map(([k, name, mine]) => {
        const avg = stats.intake[k] && stats.intake[k][sex] ? stats.intake[k][sex][group] : null;
        return { key: k, name, unit: stats.units[k], mine: Math.round(mine), avg, pct: avg ? Math.round((mine / avg) * 100) : null };
      }),
    };
  }

  /** F316: 하루 식단 리포트 */
  function dietReport(user, date) {
    const t = UserService.targets(user);
    const diets = DietService.byDate(user.userId, date);
    const sum = DietService.totals(diets.flatMap((d) => d.foods));
    const r = DietService.ratio(sum);
    const week = weekKcal(user, date);
    const meals = diets.map((d) => ({ diet: d, result: DietService.analyze(d.foods, d.type, user) }));

    const lines = [];
    if (!diets.length) {
      lines.push(`${U.prettyDate(date)}에는 기록된 식사가 없습니다. 먹은 것을 먼저 기록하면 분석해 드릴게요.`);
    } else {
      const gap = Math.round(sum.calories - t.kcal);
      const eatenTypes = diets.map((d) => d.type);
      const missing = ['아침', '점심', '저녁'].filter((m) => !eatenTypes.includes(m));

      if (gap > 0) lines.push(`하루 권장량 ${U.num(t.kcal)}kcal보다 ${U.num(gap)}kcal 더 먹었습니다.`);
      else if (missing.length && date === U.today()) lines.push(`지금까지 ${U.num(sum.calories)}kcal를 먹어서 ${U.num(-gap)}kcal가 남았습니다. 아직 ${missing.join('·')} 기록이 없어요.`);
      else if (missing.length) lines.push(`이 날은 ${U.num(sum.calories)}kcal를 먹어 권장량보다 ${U.num(-gap)}kcal 적었습니다. ${missing.join('·')} 기록이 없습니다.`);
      else lines.push(`세 끼를 모두 먹고 ${U.num(-gap)}kcal가 남았습니다. ${-gap > 400 ? '조금 부족하게 먹은 날입니다.' : '권장량 안쪽으로 잘 마무리했습니다.'}`);

      const pg = Math.round(sum.protein - t.grams.p);
      lines.push(`단백질은 ${U.num(sum.protein, 1)}g으로 목표 ${t.grams.p}g${pg >= 0 ? `보다 ${pg}g 많습니다.` : `까지 ${-pg}g 남았습니다.`} 탄·단·지 비율은 ${Math.round(r.c)} : ${Math.round(r.p)} : ${Math.round(r.f)} (목표 ${t.macro.c} : ${t.macro.p} : ${t.macro.f}) 입니다.`);

      const worst = [...meals].sort((a, b) => a.result.score - b.result.score)[0];
      if (worst && worst.result.score < 70) {
        lines.push(`가장 아쉬운 끼니는 ${worst.diet.type}(${worst.result.score}점)입니다. ${worst.result.notes[0] || ''}`);
      }

      if (missing.length && gap < 0 && date === U.today()) {
        const left = -gap;
        const best = FoodService.bestProtein(Math.min(left, 300));
        if (pg < 0 && best) lines.push(`남은 끼니에서는 ${best.name}처럼 단백질이 많은 음식을 먼저 고르세요.`);
      }
    }

    const recorded = week.filter((w) => w.meals > 0);
    let weekLine = '';
    if (recorded.length >= 3) {
      const avg = Math.round(recorded.reduce((s, w) => s + w.kcal, 0) / recorded.length);
      const over = recorded.filter((w) => w.kcal > t.kcal * 1.1).length;
      weekLine = `최근 7일 중 ${recorded.length}일을 기록했고 하루 평균 ${U.num(avg)}kcal를 먹었습니다.`;
      if (over) weekLine += ` 권장량을 10% 넘긴 날이 ${over}일 있습니다.`;
      const noBreakfast = recorded.filter((w) => !DietService.byDate(user.userId, w.date).some((d) => d.type === '아침')).length;
      if (noBreakfast >= 3) weekLine += ` 아침을 거른 날이 ${noBreakfast}일입니다.`;
    }

    return { date, target: t, sum, ratio: r, meals, lines, week, weekLine, national: compareNational(user, sum) };
  }

  /** F317: 운동 코칭 */
  function exercisePlan(user, date) {
    const t = UserService.targets(user);
    const eaten = Math.round(DietService.dayTotals(user.userId, date).calories);
    const surplus = eaten - t.kcal;
    const diseases = (user.diseaseList || []).join(' ');
    const careful = /고혈압|혈압|심장|관절|무릎|허리/.test(diseases) || user.age >= 60;

    const pool = EXERCISES.filter((e) => !careful || e.low);
    // 소모 목표: 초과분이 있으면 초과분, 없으면 목표별 기본량
    const base = { lose: 300, keep: 200, gain: 150, sugar: 200 }[user.goal] || 200;
    const burn = Math.max(surplus, base);

    const options = pool
      .filter((e) => e.kind !== 'flex')
      .map((e) => {
        const perMin = kcalPerMin(e.met, user.weight);
        return { ...e, minutes: Math.ceil(burn / perMin / 5) * 5, perMin: U.round1(perMin) };
      })
      .sort((a, b) => a.minutes - b.minutes);

    const routines = {
      lose: ['유산소 운동을 주 5회, 한 번에 30분 이상', '근력 운동은 주 2회, 큰 근육(하체·등) 위주', '식후 10분 걷기로 혈당 급상승 줄이기'],
      keep: ['유산소와 근력을 반반씩 주 4회', '하루 7천 보 이상 걷기', '주말 한 번은 평소와 다른 운동'],
      gain: ['웨이트 트레이닝 주 4회 (가슴·등 / 하체·어깨 나눠서)', '운동 후 1시간 안에 단백질 20~30g 섭취', '유산소는 주 2회, 20분 이내'],
      sugar: ['식후 15~30분 사이에 가볍게 걷기', '근력 운동 주 2~3회로 근육량 유지', '공복 고강도 운동은 피하기'],
    }[user.goal] || [];

    const cautions = [];
    if (careful) cautions.push('입력한 건강 정보(나이·질환)를 고려해 강도가 낮은 운동만 골랐습니다.');
    if (user.smoking === 'y') cautions.push('흡연 중이라면 숨이 차는 고강도 운동은 천천히 늘려가세요.');
    if (eaten === 0) cautions.push('아직 이 날의 식단 기록이 없어 목표별 기본 운동량으로 계산했습니다.');

    return { eaten, target: t.kcal, surplus, burn, options, routines, cautions };
  }

  /** 생성형 AI에 보낼 프롬프트 (개인정보는 빼고 필요한 수치만) */
  function buildPrompt(user, date, mode) {
    const t = UserService.targets(user);
    const diets = DietService.byDate(user.userId, date);
    const meals = diets.map((d) => {
      const foods = d.foods.map((f) => `${FoodService.label(f)} ${f.amount}인분(${Math.round(f.calories * f.amount)}kcal, 단${U.round1(f.protein * f.amount)}g 탄${U.round1(f.carbs * f.amount)}g 지${U.round1(f.fat * f.amount)}g)`).join(', ');
      return `- ${d.type}: ${foods}`;
    }).join('\n') || '- 기록 없음';
    const week = weekKcal(user, date).map((w) => `${w.date.slice(5)} ${w.kcal}kcal`).join(', ');
    const nat = compareNational(user, DietService.totals(diets.flatMap((d) => d.foods)));
    const natLine = nat ? nat.rows.filter((r) => r.avg).map((r) => `${r.name} ${U.num(r.avg)}${r.unit}`).join(', ') : '';

    const profile = [
      `성별 ${user.gender === 'F' ? '여성' : '남성'}, ${user.age}세, ${user.height}cm, ${user.weight}kg`,
      `목표: ${t.goal.label}, 활동량: ${UserService.ACTIVITY[user.activity] || '보통'}`,
      `흡연 ${user.smoking === 'y' ? '예' : '아니오'}, 음주 ${user.drinking === 'y' ? '예' : '아니오'}`,
      `질환: ${(user.diseaseList || []).join(', ') || '없음'}`,
      `하루 권장 ${t.kcal}kcal, 탄:단:지 목표 ${t.macro.c}:${t.macro.p}:${t.macro.f}`,
    ].join('\n');

    const task = mode === 'exercise'
      ? '이 사람의 섭취량과 목표를 보고 오늘 할 운동을 추천해 주세요. 운동 이름, 시간(분), 예상 소모 칼로리를 표로 주고, 주간 루틴을 3줄로 덧붙여 주세요. 질환이 있으면 피해야 할 운동도 알려 주세요.'
      : '이 사람의 하루 식단을 분석해 주세요. 잘한 점 1가지, 고칠 점 2가지, 다음 끼니 추천 메뉴 2가지를 이유와 함께 짧게 써 주세요.';

    return `당신은 영양사이자 운동 코치입니다. 한국어로, 친근하지만 과장 없이 답해 주세요.

[프로필]
${profile}

[${date} 식단]
${meals}

[최근 7일 섭취 칼로리]
${week}
${natLine ? `\n[참고: 2023 국민건강통계 ${nat.label} 1일 평균 섭취량]\n${natLine}\n` : ''}
[요청]
${task}`;
  }

  async function askClaude({ apiKey, model, prompt }) {
    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01',
        'anthropic-dangerous-direct-browser-access': 'true',
      },
      body: JSON.stringify({
        model,
        max_tokens: 1200,
        messages: [{ role: 'user', content: prompt }],
      }),
    });
    if (!res.ok) {
      let detail = '';
      try { detail = (await res.json()).error.message; } catch (e) { /* noop */ }
      throw new Error(`요청 실패 (${res.status}) ${detail}`);
    }
    const data = await res.json();
    return data.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n');
  }

  return { EXERCISES, ageGroup, compareNational, dietReport, exercisePlan, buildPrompt, askClaude, weekKcal };
})();
