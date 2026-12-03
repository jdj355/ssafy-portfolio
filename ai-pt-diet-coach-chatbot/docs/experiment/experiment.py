# ChatBot_PT 서버 함수를 직접 불러서 보고서용 실험 결과를 JSON으로 저장
import json
import sys
from pathlib import Path

SERVERS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(SERVERS))

import chromadb  # noqa: E402
import main  # noqa: E402
from document_utils import make_chunks  # noqa: E402

DOCS = {p.name: p.read_text(encoding="utf-8") for p in (SERVERS / "data").glob("*.md")}
FOOD = "주요식품_영양성분.md"

QUESTIONS = [
    ("닭가슴살 100g 단백질 몇 g이야?", "31g"),
    ("벌크업할 때 탄단지 비율 어떻게 해?", "50%"),
    ("30대 남성 하루 권장 칼로리는?", "2,500"),
    ("성인은 일주일에 운동 얼마나 해야 해?", "150분"),
    ("다이어트할 때 단백질 얼마나 먹어야 돼?", "1.6~2.2"),
    ("운동 후에 뭐 먹어?", None),
    ("단백질 보충제 꼭 먹어야 해?", None),
    ("파스타 맛있게 만드는 법 알려줘", None),
    ("오늘 서울 날씨 어때?", None),
]

client = chromadb.EphemeralClient()
counter = [0]


def build(names, size=250):
    counter[0] += 1
    main.collection = client.create_collection(f"exp{counter[0]}", metadata={"hnsw:space": "cosine"})
    main.CHUNK_SIZE = size
    return {n: main.add_document(n, DOCS[n]) for n in names}


def rag(q, profile=""):
    r = main.integrated_chat(main.ChatReq(message=q, profile=profile), n_results=5, debug=True)
    return {
        "answer": r["answer"],
        "rag_used": r["rag_used"],
        "source": r["source"],
        "top": [(c["source"], c["score"]) for c in r["candidates"][:3]],
    }


result = {}
all_docs = sorted(DOCS)

# A. 업로드 전/후 + 문서 없이 GPT만
food_qs = ["닭가슴살 100g 단백질 몇 g이야?", "아몬드 한 줌 칼로리 얼마야?"]
build([n for n in all_docs if n != FOOD])
before = {q: rag(q) for q in food_qs}
main.add_document(FOOD, DOCS[FOOD])
after = {q: rag(q) for q in food_qs}
plain = {q: main.chat(main.ChatReq(message=q))["answer"] for q in food_qs}
result["A_upload"] = {"before": before, "after": after, "gpt_only": plain}

# B. 전체 문서 기준 질문별 유사도 → 기준값별 통과 청크 수
build(all_docs)
thresholds = [0.15, 0.22, 0.35, 0.45]
rows = []
for q, kw in QUESTIONS:
    cands = main.search_chunks(q, 8)
    rows.append({
        "q": q,
        "top1": cands[0]["score"],
        "top1_source": cands[0]["source"],
        "top1_has_answer": (kw in cands[0]["text"]) if kw else None,
        "pass": {t: sum(c["score"] >= t for c in cands) for t in thresholds},
    })
result["B_threshold"] = rows

# D. 내 정보를 검색어에 섞었을 때
prof = "목표: 벌크업, 체중: 70kg, 성별: 남성"
d_rows = []
for q in ["하루 식단 짜줘", "운동 후에 뭐 먹어?", "닭가슴살 100g 단백질 몇 g이야?"]:
    plain_c = main.search_chunks(q, 3)
    mixed_c = main.search_chunks(f"[내 정보] {prof}\n{q}", 3)
    d_rows.append({
        "q": q,
        "plain": [(c["source"], c["score"], c["text"][:40]) for c in plain_c],
        "mixed": [(c["source"], c["score"], c["text"][:40]) for c in mixed_c],
    })
result["D_profile_in_query"] = d_rows

# E. 목표별 답변 + 문서 밖 질문 답변
result["E_answers"] = {
    "diet": rag("하루 식단 짜줘", "목표: 다이어트, 체중: 70kg, 성별: 남성"),
    "bulk": rag("하루 식단 짜줘", "목표: 벌크업, 체중: 70kg, 성별: 남성"),
    "no_profile": rag("하루 식단 짜줘"),
    "out_of_doc": rag("파스타 맛있게 만드는 법 알려줘"),
}

# C. 청크 크기별 비교
c_rows = []
for size in [100, 250, 500]:
    counts = build(all_docs, size)
    hits, scores = 0, []
    for q, kw in QUESTIONS[:5]:
        top = main.search_chunks(q, 1)[0]
        hits += kw in top["text"]
        scores.append(top["score"])
    c_rows.append({"size": size, "chunks": sum(counts.values()), "top1_hit": f"{hits}/5",
                   "avg_top1": round(sum(scores) / len(scores), 4)})
result["C_chunk_size"] = c_rows

OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("saved", OUT)
