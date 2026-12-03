// =====================================================================
// Step 4. RAG — "찾은 문서를 근거로 GPT가 답하고, 근거가 있었는지 보여준다"
// ---------------------------------------------------------------------
// [이 Step의 의미]
//   Step 2의 검색(R) + Step 1의 GPT 답변(G) = RAG (Retrieval-Augmented Generation)
//   서버가 질문과 비슷한 문서 조각을 찾아 GPT에게 함께 건네고, GPT는 그 조각을 근거로 자연스러운 문장으로 답합니다.
//   화면은 '문서를 참고했는지'를 배지로 보여줘서, 사용자가 답을 얼마나 믿을지 판단할 수 있게 합니다.
//
// [배우는 것]  응답 값(rag_used)에 따라 화면 바꾸기, 요소를 맨 앞에 넣기(prepend)
//
// [사용하는 API]  POST /integrated-chat
//     요청 {"message": "질문"}
//     응답 {
//       "answer":     "GPT 답변",
//       "source":     "SSAFY_GUIDE.md"   또는 "ChatGPT 일반 지식 (문서 미참고)",
//       "rag_used":   true / false,      ← 기준을 넘는 문서를 찾아서 GPT에게 줬는지
//       "references": [{"source": "SSAFY_GUIDE.md", "similarity": 0.45}, ...]
//     }
//
// [확인할 것]
//   - "공가는 며칠까지 쓸 수 있어?" → [문서 참고] 배지 + 규정대로 답 + 출처
//   - "파스타 맛있게 만드는 법"      → [일반 지식 (문서 없음)] 배지
//   - Step 2와 같은 질문인데, 원문 조각 대신 '대화하듯 다듬어진 답'이 나오는 것 비교
//
// [AI 관점]
//   - GPT는 SSAFY 규정을 학습한 적이 없지만, 질문과 함께 규정 조각을 건네받았기 때문에 답할 수 있습니다.
//   - 서버의 프롬프트에 "문서에 없는 내용은 지어내지 말 것"이라는 규칙이 있어 환각(지어내기)을 줄입니다.
//   - 한계: 검색이 엉뚱한 조각을 가져오면 GPT도 엉뚱하게 답합니다. → RAG의 품질은 '검색 품질'에 달려 있습니다.
// =====================================================================
const API_BASE_URL = "http://localhost:8000";

const chatWindow = document.getElementById("chat-window");
const inputElement = document.getElementById("user-input");
const sendButton = document.getElementById("send-btn");

const uploadPanel = document.getElementById("upload-panel");
const uploadToggle = document.getElementById("upload-toggle");
const uploadForm = document.getElementById("upload-form");
const uploadStatus = document.getElementById("upload-status");
const docList = document.getElementById("doc-list");

const goalButtons = document.querySelectorAll(".goal-btn");
const weightInput = document.getElementById("weight-input");
const genderSelect = document.getElementById("gender-select");
const suggestionButtons = document.querySelectorAll(".suggestion-btn");

inputElement.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.isComposing) {
        sendMessage();
    }
});

// =====================================================
// 채팅 (RAG)
// =====================================================
async function sendMessage(presetMessage) {
    // 추천 질문 버튼은 presetMessage로 질문을 넘겨줍니다 (전송 버튼은 클릭 이벤트가 넘어오므로 문자열일 때만 사용)
    const userMessage = typeof presetMessage === "string" ? presetMessage : inputElement.value.trim();
    if (userMessage === "" || sendButton.disabled) {
        return;
    }

    const profile = getProfile();
    addMessage(userMessage, "user", profile || undefined);
    inputElement.value = "";

    setLoading(true);
    const loadingBubble = addMessage("PT 선생님이 식단을 고민하고 있어요", "loading");

    try {
        // ① /search → /integrated-chat
        const response = await fetch(`${API_BASE_URL}/integrated-chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: userMessage, profile: profile }),
        });
        const data = await parseResponse(response);

        showRagAnswer(data);
    } catch (error) {
        console.error("오류 발생:", error);
        addMessage("오류가 발생했어요: " + error.message, "error");
    } finally {
        loadingBubble.remove();
        setLoading(false);
        inputElement.focus();
    }
}

// RAG 답변을 배지 + 본문 + 출처 형태로 보여줍니다.
// 서버 응답 예) { answer: "...", source: "SSAFY_GUIDE.md", rag_used: true,
//                references: [{ source: "SSAFY_GUIDE.md", similarity: 0.62 }, ...] }
function showRagAnswer(data) {
    // ③ 어떤 문서 조각을 근거로 썼는지 Console에서 확인
    console.log("문서 참고 여부:", data.rag_used);
    console.table(data.references);

    const bubble = addMessage(data.answer, "bot", "출처: " + data.source);

    // ② 문서 참고 여부 배지를 말풍선 맨 앞에 붙이기
    const badge = document.createElement("span");
    badge.classList.add("badge", data.rag_used ? "badge-doc" : "badge-general");
    badge.textContent = data.rag_used ? "문서 참고" : "일반 지식 (문서 없음)";
    bubble.prepend(badge);
}

// =====================================================
// 내 정보 (운동 목표 · 체중 · 성별)
// =====================================================
let selectedGoal = "";

goalButtons.forEach(function (button) {
    button.addEventListener("click", function () {
        // 같은 버튼을 다시 누르면 선택 해제
        selectedGoal = selectedGoal === button.dataset.goal ? "" : button.dataset.goal;
        goalButtons.forEach(function (b) {
            b.classList.toggle("active", b.dataset.goal === selectedGoal);
        });
    });
});

// 고른 정보만 모아서 "목표: 벌크업, 체중: 70kg, 성별: 남성" 형태로 만듭니다. (아무것도 없으면 "")
function getProfile() {
    const parts = [];
    if (selectedGoal) parts.push("목표: " + selectedGoal);
    if (weightInput.value) parts.push("체중: " + weightInput.value + "kg");
    if (genderSelect.value) parts.push("성별: " + genderSelect.value);
    return parts.join(", ");
}

// 추천 질문: 버튼 글자를 그대로 질문으로 보냅니다.
suggestionButtons.forEach(function (button) {
    button.addEventListener("click", function () {
        sendMessage(button.textContent);
    });
});

// =====================================================
// 문서 업로드 (Step 3과 동일)
// =====================================================
uploadPanel.classList.add("hidden");
uploadToggle.addEventListener("click", function () {
    const isHidden = uploadPanel.classList.toggle("hidden");
    uploadToggle.textContent = isHidden ? "문서 추가" : "닫기";
});

uploadForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const formData = new FormData(uploadForm);
    const submitButton = uploadForm.querySelector("button");

    setUploadStatus("업로드 및 학습 중... (문서가 크면 시간이 걸려요)", "loading");
    submitButton.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/upload`, {
            method: "POST",
            body: formData,
        });
        const data = await parseResponse(response);

        setUploadStatus(data.message, "success");
        uploadForm.reset();
        addMessage(`'${data.filename}' 문서를 학습했어요. 이제 이 문서 내용으로 질문해보세요!`, "bot");
        loadDocuments();
    } catch (error) {
        console.error("업로드 오류:", error);
        setUploadStatus("오류가 발생했어요: " + error.message, "error");
    } finally {
        submitButton.disabled = false;
    }
});

function setUploadStatus(message, state) {
    uploadStatus.textContent = message;
    uploadStatus.className = state;
}

async function loadDocuments() {
    try {
        const response = await fetch(`${API_BASE_URL}/documents`);
        const data = await parseResponse(response);

        const names = data.documents.map(function (doc) {
            return `${doc.source}(${doc.chunks})`;
        });
        docList.textContent = names.length > 0
            ? "학습된 문서: " + names.join(", ")
            : "학습된 문서가 없습니다.";
    } catch (error) {
        docList.textContent = "";
    }
}

loadDocuments();

// =====================================================
// 공통 함수
// =====================================================
function addMessage(text, type, sourceText) {
    const divTag = document.createElement("div");
    divTag.classList.add("message", type);
    divTag.textContent = text;   // 본문을 먼저 넣고

    if (sourceText) {            // 출처 태그는 나중에 붙이기 (순서가 반대면 태그가 지워짐)
        const sourceTag = document.createElement("div");
        sourceTag.classList.add("source-tag");
        sourceTag.textContent = sourceText;
        divTag.appendChild(sourceTag);
    }

    chatWindow.appendChild(divTag);
    chatWindow.scrollTop = chatWindow.scrollHeight;
    return divTag;
}

// 업로드 실패 이유는 message, 채팅 오류 이유는 detail에 담겨 옵니다.
async function parseResponse(response) {
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.detail || data.message || "서버 오류");
    }
    return data;
}

function setLoading(isLoading) {
    sendButton.disabled = isLoading;
}
