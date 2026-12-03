"""F3022 용 색인 만들기 — 2회차 drugs.json(200건)을 drug_meta 에 색인. 다시 실행해도 중복 없음.

실행 (backend 폴더에서):  python build_index.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

from rag import index  # noqa: E402

if __name__ == "__main__":
    n = index.build()
    print(f"새로 쓴 항목 {n}건, 색인 총 {index.count()}건 → {index.CHROMA_DIR}")
