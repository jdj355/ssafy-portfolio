"""
음식 DB 엑셀(20241227_음식DB.xlsx) → db/foods.json 변환

  python tools/convert_food_db.py data-src/20241227_음식DB.xlsx

- 영양성분은 엑셀 그대로 '100g(또는 100ml) 기준' 값으로 저장한다.
- 빈 칸은 null 로 둔다. (앱에서는 자바 버전처럼 0으로 계산하고 '일부 성분 없음'으로 표시)
- weight: 식품중량(1회 제공량, g 또는 ml). 앱에서 1인분 = weight 로 환산한다.
필요: pip install openpyxl
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

COLS = {
    'code': '식품코드',
    'name': '식품명',
    'group': '식품대분류명',
    'calories': '에너지(kcal)',
    'protein': '단백질(g)',
    'fat': '지방(g)',
    'carbs': '탄수화물(g)',
    'sugar': '당류(g)',
    'sodium': '나트륨(mg)',
    'base': '영양성분함량기준량',
    'weight': '식품중량',
    'maker': '업체명',
}


def num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    s = str(v).replace(',', '').strip()
    try:
        return round(float(s), 2)
    except ValueError:
        return None  # '-', '' 등


def grams(v):
    m = re.match(r'\s*([0-9.]+)\s*(g|ml|m)?', str(v or ''))
    return float(m.group(1)) if m else None


def main(src, out):
    ws = openpyxl.load_workbook(src, read_only=True).worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    ix = {k: header.index(v) for k, v in COLS.items()}

    foods = []
    for r in rows:
        name = (r[ix['name']] or '').strip()
        if not name:
            continue
        maker = (r[ix['maker']] or '').strip()
        food = {
            'name': name,
            'calories': num(r[ix['calories']]),
            'protein': num(r[ix['protein']]),
            'carbs': num(r[ix['carbs']]),
            'fat': num(r[ix['fat']]),
            'sugar': num(r[ix['sugar']]),
            'sodium': num(r[ix['sodium']]),
            'group': (r[ix['group']] or '').replace('ᆞ', '·').strip(),
            'base': (r[ix['base']] or '100g').replace('당', '').strip(),
            'weight': grams(r[ix['weight']]),
            'code': r[ix['code']],
        }
        if maker and maker != '해당없음':
            food['maker'] = maker
        foods.append(food)

    Path(out).write_text(json.dumps(foods, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'{len(foods)}건 → {out}')


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else 'data-src/20241227_음식DB.xlsx'
    out = sys.argv[2] if len(sys.argv) > 2 else 'db/foods.json'
    main(src, out)
