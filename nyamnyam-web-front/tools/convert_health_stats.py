"""
2023 국민건강통계(엑셀) → db/health-stats.json 변환

  python tools/convert_health_stats.py "data-src/09-2. 영양소 섭취.xlsx"

'09-2. 영양소 섭취.xlsx' 의 2023년 1일 평균 섭취량을 성별·연령대별로 뽑는다.
앱에서는 "같은 성별·연령대 한국인 평균"과 내 섭취량을 비교할 때 쓴다.
필요: pip install openpyxl
"""
import json
import sys
from pathlib import Path

import openpyxl

SHEETS = {
    'calories': ('27.에너지', 'kcal'),
    'protein': ('29.단백질', 'g'),
    'fat': ('30.지방', 'g'),
    'carbs': ('37.탄수화물', 'g'),
    'sugar': ('39.당', 'g'),
    'sodium': ('42.나트륨', 'mg'),
}
AGES = ['1-9', '10-18', '19-29', '30-39', '40-49', '50-59', '60-69', '70+']
SEX = {'전체': 'all', '남자': 'M', '여자': 'F'}


def to_float(v):
    try:
        return float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return None


def read_sheet(ws):
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    hdr = next(r for r in rows if r[1] == '구 분')
    col = max(i for i, v in enumerate(hdr) if v and '23' in str(v))  # 2023년 열
    out, sex, in_age = {}, None, False
    for r in rows:
        if r[1] in SEX:
            sex = SEX[r[1]]
            in_age = False
            out.setdefault(sex, {})
        label = str(r[2] or '').strip()
        if label == '연령(세)':
            in_age = True
            continue
        if sex and label == '19세이상' and not in_age:
            out[sex]['19+'] = to_float(r[col + 1])
        if sex and in_age and label in AGES and label not in out[sex]:
            out[sex][label] = to_float(r[col + 1])
        if in_age and label in ('1-2',):
            in_age = False  # 두 번째 연령 구분(1-2, 3-5 …)은 쓰지 않음
    return out


def main(src, out):
    wb = openpyxl.load_workbook(src, read_only=True)
    data = {
        'source': '2023 국민건강통계(질병관리청), 09-2 영양소 섭취 — 1일 평균 섭취량',
        'year': 2023,
        'units': {k: u for k, (_, u) in SHEETS.items()},
        'ages': AGES,
        'intake': {k: read_sheet(wb[s]) for k, (s, _) in SHEETS.items()},
    }
    Path(out).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('→', out)


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else 'data-src/09-2. 영양소 섭취.xlsx'
    out = sys.argv[2] if len(sys.argv) > 2 else 'db/health-stats.json'
    main(src, out)
