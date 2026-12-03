"""항목 메타데이터 색인 스크립트. (F2001, F2002)

    python build_index.py            # 200건 색인 (다시 실행해도 중복 없음)
    python build_index.py --show 1   # 색인 텍스트 예시 1건 출력 (4.1 검증용)
"""
import sys

import config
from data_prep.drugs import load_drugs, to_index_text
from store.vectorstore import count, index_drugs


def main() -> None:
    if not config.GMS_KEY:
        sys.exit("GMS_KEY 가 .env 에 없습니다. .env.example 을 복사해 .env 를 만드세요.")

    drugs = load_drugs()
    print(f"로드한 항목: {len(drugs)}건")

    if "--show" in sys.argv:
        n = int(sys.argv[sys.argv.index("--show") + 1])
        for d in drugs[:n]:
            print("-" * 60)
            print(to_index_text(d))
        print("-" * 60)

    before = count(config.META_COLLECTION)
    written = index_drugs(drugs)
    after = count(config.META_COLLECTION)
    print(f"{config.META_COLLECTION} 청크 수: {before} → {after} (새로 쓰거나 바뀐 항목 {written}건)")
    print("항목 수와 청크 수가 같으면 정상입니다." if after == len(drugs)
          else "항목 수와 청크 수가 다릅니다. 데이터를 확인하세요.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
