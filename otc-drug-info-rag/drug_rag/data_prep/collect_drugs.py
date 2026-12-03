import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

URL = "https://apis.data.go.kr/1471000/DrbEasyDrugInfoService/getDrbEasyDrugList"
API_KEY = os.getenv("DRUG_API_KEY")

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RAW_PATH = DATA_DIR / "drugs_raw.json"
OUT_PATH = DATA_DIR / "drugs.json"

PAGE_SIZE = 100
SLEEP_SEC = 0.3
MAX_RETRY = 3
PER_GROUP = 25
TARGET_TOTAL = 200

GROUPS = [
    ("해열·진통", ["해열", "진통", "두통", "치통", "생리통"]),
    ("감기·기침", ["감기", "기침", "가래", "콧물", "코막힘"]),
    ("소화·위장", ["소화", "위산", "속쓰림", "위통", "제산", "식욕"]),
    ("변비·설사", ["변비", "설사", "정장"]),
    ("근육·관절", ["근육통", "관절", "요통", "타박", "염좌", "어깨"]),
    ("피부", ["상처", "피부", "습진", "가려움", "무좀", "화상"]),
    ("알레르기", ["알레르기", "두드러기", "비염"]),
    ("눈", ["눈의", "결막", "안구"]),
]

FIELDS = {
    "itemSeq": "item_id",
    "itemName": "name",
    "entpName": "company",
    "efcyQesitm": "efficacy",
    "useMethodQesitm": "usage",
    "atpnWarnQesitm": "warning",
    "atpnQesitm": "caution",
    "intrcQesitm": "interaction",
    "seQesitm": "side_effect",
    "depositMethodQesitm": "storage",
    "updateDe": "updated",
}


def clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(text))
    return re.sub(r"\s+", " ", text).strip()


def fetch_page(page_no):
    params = {"serviceKey": API_KEY, "pageNo": page_no,
              "numOfRows": PAGE_SIZE, "type": "json"}
    for attempt in range(1, MAX_RETRY + 1):
        try:
            res = requests.get(URL, params=params, timeout=15)
            res.raise_for_status()
            body = res.json()["body"]
            return body.get("items") or [], body["totalCount"]
        except Exception as e:
            wait = attempt * 2
            print(f"  page {page_no} 실패({attempt}/{MAX_RETRY}): {e} -> {wait}s 후 재시도")
            time.sleep(wait)
    raise RuntimeError(f"page {page_no} 수집 실패")


def fetch_all():
    items, total = fetch_page(1)
    pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
    print(f"전체 {total}건, {pages}페이지")
    for p in range(2, pages + 1):
        time.sleep(SLEEP_SEC)
        page_items, _ = fetch_page(p)
        items.extend(page_items)
        print(f"  {p}/{pages} 페이지 완료 (누적 {len(items)}건)")
    return items


def normalize(raw_items):
    seen = {}
    for it in raw_items:
        row = {new: clean(it.get(old)) for old, new in FIELDS.items()}
        if row["item_id"] and row["efficacy"]:
            seen[row["item_id"]] = row
    return list(seen.values())


def pick_balanced(drugs):
    def richness(d):
        return sum(len(d[k]) for k in ("caution", "interaction", "side_effect"))

    picked, used = [], set()
    for group, keywords in GROUPS:
        cands = [d for d in drugs if d["item_id"] not in used
                 and any(k in d["efficacy"] for k in keywords)]
        cands.sort(key=richness, reverse=True)
        for d in cands[:PER_GROUP]:
            d["group"] = group
            picked.append(d)
            used.add(d["item_id"])
        print(f"  {group}: {min(len(cands), PER_GROUP)}건")
    return picked[:TARGET_TOTAL]


def main():
    if not API_KEY:
        sys.exit("DRUG_API_KEY 가 .env 에 없습니다.")
    DATA_DIR.mkdir(exist_ok=True)

    if RAW_PATH.exists() and "--refresh" not in sys.argv:
        print(f"캐시 사용: {RAW_PATH}")
        raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    else:
        raw = fetch_all()
        RAW_PATH.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    drugs = normalize(raw)
    print(f"정리 후 {len(drugs)}건 (중복 제거)")

    picked = pick_balanced(drugs)
    out = {
        "source": "식품의약품안전처_의약품개요정보(e약은요), 공공데이터포털",
        "source_url": "https://www.data.go.kr/data/15075057/openapi.do",
        "collected_at": date.today().isoformat(),
        "count": len(picked),
        "items": picked,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장 완료: {OUT_PATH} ({len(picked)}건)")


if __name__ == "__main__":
    main()
