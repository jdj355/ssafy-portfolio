"""터미널 확인용: 약 1개에 질문 1개를 끝까지 흘려 본다. (4.2~4.3 검증 캡처용)

    python scripts_check.py "타이레놀" "술 마신 다음 날 먹어도 돼?"
"""
import sys

from collect.collector import collect_for_drug
from data_prep.drugs import load_drugs
from rag.graph import build_graph, cited_sources, run


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    keyword, question = sys.argv[1], sys.argv[2]
    drug = next(d for d in load_drugs() if keyword in d["name"])
    print("약:", drug["name"])

    summary = collect_for_drug(drug, question, on_step=lambda m: print("  ·", m))
    print("성분 검색어:", summary["ingredients"])
    print("일반 검색어:", summary["keywords"])
    print("이미 수집한 검색어:", summary["cached"])
    print("색인한 문서:", [(d["title"], d["chunks"], "자체" if d["self"] else "") for d in summary["indexed"]])
    print("버린 후보:", summary["rejected"])

    print("\n그래프:", build_graph().get_graph().draw_mermaid() if "--graph" in sys.argv else "(--graph 로 출력)")
    result = run(drug["item_id"], drug["name"], question)
    print("\n검색된 근거:")
    for i, s in enumerate(result["sources"], start=1):
        print(f"  [근거 {i}] {s['label']} · {s['title']} · {s['id']}")
    print("\n답변:\n", result["answer"])
    print("\n인용된 근거:", [f"[근거 {i}] {s['title']}" for i, s in cited_sources(result["answer"], result["sources"])])


if __name__ == "__main__":
    main()
