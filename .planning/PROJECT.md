# 道輝 — 多語言知識庫

## What This Is

道輝（yiguandao-kb）是一貫道內部知識庫系統，基於 RAG 架構，讓道親能夠用自然語言查詢一貫道典籍。目前系統已支援中文問答，本次里程碑的目標是擴充為多語言支援，讓海外道親也能用自己的語言（首先英文）查詢典籍，並獲得對應語言的回答。典籍文件仍以中文為主。

## Core Value

不懂中文的海外道親，也能透過系統理解一貫道典籍內容——用英文問，得到英文的正確解答，答案來源仍是中文原典。

## Requirements

### Validated

- ✓ 文件匯入 Pipeline（PDF/DOCX → 分段 → 向量化 → Milvus） — 既有功能
- ✓ RAG 混合搜索（Dense Vector + BM25 + RRF） — 既有功能
- ✓ LLM 回答生成（Ollama Gemma3 / xAI Grok，可切換） — 既有功能
- ✓ 查詢強化 + 一貫道術語表（glossary.py） — 既有功能
- ✓ 安全防護（Prompt Injection 偵測、內容過濾） — 既有功能
- ✓ JWT 認證 + FastAPI + SSE 串流輸出 — 既有功能
- ✓ Docker Compose 全棧部署 — 既有功能

### Active

- [ ] 換用 bge-m3 Embedding（支援中英 cross-lingual 語意搜索）
- [ ] 重建 Milvus 向量庫（bge-m3 為 1024 維，現行 nomic 為 768 維）
- [ ] 多語言 RAG Pipeline（語言偵測 → 跨語言搜索 → 對應語言回答）
- [ ] 多語言 Prompt 模板（系統 Prompt 依語言切換）
- [ ] 多語言術語表擴充（英文術語對照 + 翻譯對齊）
- [ ] 前後端語言偏好傳遞（API 支援 `language` 參數）
- [ ] 前端 UI 語言切換按鈕（右上角，中 / EN）
- [ ] UI 文字 i18n（中文 / 英文字串分離）

### Out of Scope

- 典籍文件英文化 — 原典以中文為主，翻譯非本里程碑目標
- 查詢翻譯 fallback（方法 A） — 已決定採用 bge-m3（方法 B），不做翻譯中間層
- 日文、馬來文等其他語言 — 架構可擴充，但首版只上英文
- 行動 App — Web 優先

## Context

- 現行 Embedding：`nomic-embed-text`（768 維，中文優化）
- 目標 Embedding：`bge-m3`（1024 維，中英 cross-lingual，MTEB 評測優異）
- 換 Embedding 模型**必須清空 Milvus 重新匯入**所有典籍
- 前端目前是 `frontend/index.html`（Tailwind CSS 單頁應用）
- 一貫道術語（如「天道」「三寶」「五教」「辦道」）翻譯後語意容易走樣，cross-lingual embedding 比查詢翻譯更可靠
- 現有 `src/finetuning/glossary.py` 有術語表，需擴充英文對照

## Constraints

- **Tech Stack**: 維持 FastAPI + LangChain + Milvus + PostgreSQL，不換核心框架
- **Embedding 維度**: 換模型後 Milvus Collection 需重建（1024 維）
- **語言擴充性**: i18n 架構需能輕鬆新增第三種語言（馬來文、日文等）
- **本機部署**: Ollama 模式須能在本機執行，不強制雲端

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 採用 bge-m3 而非查詢翻譯 | 一貫道術語翻譯後語意易走樣，cross-lingual embedding 更直接可靠 | — Pending |
| 首版只支援英文 | 先驗證架構正確性，後續可快速新增語言 | — Pending |
| UI 右上角語言切換按鈕 | 用戶操作直觀，不依賴瀏覽器語言設定 | — Pending |

---
*Last updated: 2026-03-16 after initialization*
