"""4.1 Tool 확인 (F3001 ~ F3004) — Tool 목록과 정상 · 실패 호출 결과를 찍고 docs/verification 에 남긴다.

실행 (backend 폴더에서):  python check_tools.py
"""
import json
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")   # Windows 콘솔(cp949)에서도 깨지지 않게

import config  # noqa: E402
from tools.registry import TOOLS, catalog  # noqa: E402

lines: list[str] = []


def log(s=""):
    print(s)
    lines.append(s)


def short(r):
    if not r["ok"]:
        return f"FAIL {r['error']['code']} — {r['error']['message']}"
    return "OK " + json.dumps(r["data"], ensure_ascii=False)[:600]


def trial(label, tool, **args):
    r = TOOLS[tool].run(**args)
    log(f"- [{label}] `{tool}({', '.join(f'{k}={v!r}' for k, v in args.items())})`")
    log(f"  - {short(r)}")
    return r


def without_key(name, fn):
    saved = os.environ.pop(name, None)
    try:
        return fn()
    finally:
        if saved is not None:
            os.environ[name] = saved


def main():
    log(f"# Tool 확인 ({datetime.now():%Y-%m-%d %H:%M})\n")
    log("## 등록된 Tool")
    for c in catalog():
        log(f"- **{c['name']}** ({c['kind']}, {c['source']}) — {c['description']}")
        log(f"  - 입력: `{json.dumps(c['parameters']['properties'], ensure_ascii=False)}` "
            f"필수 {c['parameters'].get('required')}")

    log("\n## F3002 search_drugs")
    r = trial("정상", "search_drugs", symptom="해열", form="시럽")
    trial("요청≠조회 기준(별칭)", "search_drugs", symptom="열")
    trial("기본값(limit 생략)", "search_drugs", symptom="기침")
    trial("빈 입력", "search_drugs", symptom="")
    trial("결과 없음", "search_drugs", symptom="zzqqxx")
    log("- [키 없음]")
    log("  - " + short(without_key(config.DATA_GO_KR_KEY_NAME,
                                   lambda: TOOLS["search_drugs"].run(symptom="해열"))))

    log("\n## F3003 get_drug_safety (search_drugs 의 item_id 를 이어 받음)")
    if r["ok"]:
        first = r["data"]["items"][0]
        trial("정상(이어받기)", "get_drug_safety", item_id=first["item_id"], item_name=first["name"])
    trial("잘못된 입력", "get_drug_safety", item_id="abc")
    trial("없는 코드", "get_drug_safety", item_id="999999999")

    log("\n## F3004 search_pharmacies")
    sat = date.today() + timedelta(days=(5 - date.today().weekday()) % 7)
    trial("정상", "search_pharmacies", location="역삼역", visit_date=sat.isoformat())
    trial("날짜 기본값", "search_pharmacies", location="역삼역")
    trial("결과 없음(반경 작음)", "search_pharmacies", location="한라산 백록담", radius_m=100)
    trial("위치 못 찾음", "search_pharmacies", location="zzqqxx없는곳")
    trial("잘못된 날짜", "search_pharmacies", location="역삼역", visit_date="2026/11/21")
    log("- [키 없음]")
    log("  - " + short(without_key(config.KAKAO_KEY_NAME,
                                   lambda: TOOLS["search_pharmacies"].run(location="역삼역"))))

    out = config.PROJECT_ROOT / "docs" / "verification"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"tools_{datetime.now():%Y%m%d_%H%M}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n→ {path}")


if __name__ == "__main__":
    main()
