# Pitfalls Research

**Domain:** Multilingual RAG — Cross-lingual Chinese-to-English knowledge base (Yiguandao religious texts)
**Researched:** 2026-03-16
**Confidence:** HIGH (Milvus/bge-m3 bugs confirmed via official GitHub issues; language patterns confirmed via multiple research papers)

---

## Critical Pitfalls

### Pitfall 1: Milvus Collection Drop Without a Safety Net

**What goes wrong:**
The migration from `nomic-embed-text` (768-dim) to `bge-m3` (1024-dim) requires dropping and recreating the Milvus collection. Dropping a Milvus collection is irreversible and permanent. If the re-ingestion script fails halfway through, all vectors are gone and re-ingestion must restart from scratch with no rollback option.

**Why it happens:**
Milvus does not support in-place schema changes for vector field dimensions. Developers assume the re-ingestion script is safe to run and skip backup planning. The project already has a working collection (`yiguandao_kb`) that will be destroyed.

**How to avoid:**
1. Before running any migration, export a list of all ingested source documents from PostgreSQL (the metadata store) so re-ingestion can be verified against a known-good list.
2. Create the new collection under a temporary name (e.g., `yiguandao_kb_bge`) first, run full ingestion, verify chunk count and sample queries, then atomically rename or swap at the application layer via `MILVUS_COLLECTION` env var.
3. Never drop the old collection until the new collection passes smoke tests.
4. Write the migration as an idempotent script: if the new collection already exists with the correct count, skip rather than re-run.

**Warning signs:**
- Migration script uses `utility.drop_collection(COLLECTION_NAME)` as its first step.
- No chunk count verification step after ingestion completes.
- No fallback env var pointing to the old collection name.

**Phase to address:** Milvus migration phase (embedding swap). This is the highest-risk single operation in the milestone.

---

### Pitfall 2: Ollama bge-m3 Token-Boundary Vector Discontinuity Bug

**What goes wrong:**
When running `bge-m3` through Ollama (the current inference backend), vectors generated for text crossing the 512-token boundary change discontinuously. A chunk at 512 tokens and the same chunk at 513 tokens produce vectors with cosine similarity of ~0.1 rather than ~0.99. The same boundary exists at 1025 and 1537 tokens. This causes cross-lingual retrieval to silently fail for longer scripture passages — the embedding is stored correctly but query recall drops dramatically.

**Why it happens:**
This is a confirmed bug specific to the Ollama implementation of bge-m3 (GitHub issue #11856). It does not occur when using vLLM or text-embedding-inference (TEI). The bug relates to how Ollama handles positional encoding at chunk boundaries.

**How to avoid:**
- Hard-limit all chunks to 480–500 tokens (well below the 512-token boundary) when using Ollama as the embedding backend.
- Add an assertion in `EmbeddingService` that no chunk exceeds this token count before embedding.
- Alternatively, use a Python-native bge-m3 invocation via `FlagEmbedding` library directly rather than through Ollama. `FlagEmbedding` is the official BAAI implementation and does not exhibit this boundary bug.
- If using Ollama is a firm constraint, add a verification step post-ingestion: embed a known long passage twice (once under 512 tokens, once over) and assert cosine similarity > 0.9.

**Warning signs:**
- Chunker output includes chunks longer than 500 tokens.
- Cross-lingual retrieval tests pass for short queries but fail for longer scripture passages.
- Cosine similarity scores for semantically related passages drop suddenly in logs.

**Phase to address:** Embedding migration phase, specifically in the chunker configuration and EmbeddingService validation step.

---

### Pitfall 3: LLM Ignores Language Instruction and Responds in Chinese

**What goes wrong:**
The current system prompt (`_SYSTEM_PROMPT` in `pipeline.py`) explicitly instructs the LLM to respond in Traditional Chinese. When adding multilingual support, developers simply swap the system prompt for an English-language version when the user's query is detected as English. However, the retrieved context is always Chinese scripture text. Many LLMs — especially smaller models like Gemma3 running locally via Ollama — are strongly biased toward the language of the retrieved context and will respond in Chinese regardless of the system-prompt language instruction.

**Why it happens:**
Research confirms that LLMs with predominantly English or Chinese training data exhibit language pull toward the dominant language of the retrieved context, not the instruction language. This is particularly pronounced in cross-lingual RAG where source documents are Chinese but the user query is English. The LLM's in-context language signal (Chinese context paragraphs) overrides a single system-prompt directive.

**How to avoid:**
- Repeat the language instruction in multiple places: system prompt, immediately before each retrieved context block, and as the final instruction before the HumanMessage.
- Use explicit phrasing: "IMPORTANT: Your response MUST be in English. The source passages below are in Chinese but your answer must be written in English only."
- In the `_build_context` method, add a language anchor header before the context: "[Source passages in Chinese — respond in English]\n".
- Add a post-generation check: detect the output language and if wrong, append a corrective re-prompt (one retry loop).
- Test specifically with Gemma3 and Grok against Chinese-context, English-query scenarios. Do not assume English instructions work until empirically verified with each LLM provider.

**Warning signs:**
- English queries returning Chinese answers in manual testing.
- LLM response language accuracy not included in evaluation metrics.
- System prompt only mentions language once.

**Phase to address:** Multilingual prompt engineering phase.

---

### Pitfall 4: BM25 Tokenizer Fails Silently for English Queries Against Chinese Corpus

**What goes wrong:**
The existing `HybridSearchEngine` uses `_tokenize_zh` (character-level / jieba) as a single tokenizer for all text including BM25 indexing. When an English user query is issued, jieba tokenizes English words incorrectly (treating each letter as a separate token in character-level fallback), producing a BM25 component that contributes noise rather than signal. The RRF fusion still runs, so results appear — but the BM25 re-ranking step actively degrades precision for English queries instead of improving it.

**Why it happens:**
The tokenizer was designed for Chinese-only use. In a multilingual system, a single tokenizer cannot correctly handle both Chinese (which needs character/word segmentation) and English (which needs whitespace tokenization and stemming). The failure is silent because BM25 still returns scores — they are just meaningless for English input.

**How to avoid:**
- Detect query language before the BM25 step.
- For English queries: tokenize with whitespace splitting + basic stopword removal instead of jieba.
- For Chinese queries: continue using jieba.
- Consider disabling BM25 entirely for English queries and relying on dense vector retrieval only, since bge-m3's cross-lingual dense retrieval handles this case well. BM25 on Chinese-only corpus adds no value for English keyword matching.
- If BM25 is retained for both languages, use a language-aware tokenizer (e.g., split on language boundaries within mixed text).

**Warning signs:**
- English query results are identical to pure dense-retrieval results (BM25 providing no re-ranking lift).
- BM25 scores for English queries are uniformly near-zero or uniformly similar (no differentiation).
- No language detection before the `_tokenize_zh` call in `hybrid_search.py`.

**Phase to address:** Multilingual RAG pipeline phase, specifically BM25 adaptation for bilingual queries.

---

### Pitfall 5: Domain Terminology Untranslated in English Glossary Leads to Retrieval Misses

**What goes wrong:**
The existing `YIGUANDAO_GLOSSARY` in `glossary.py` contains Chinese terms with Chinese definitions. The `PromptOptimizer.enhance_query` method normalizes Chinese aliases to canonical Chinese terms. When an English user asks about "the three treasures" or "the five religions," the alias map has no English entries, so query enhancement is skipped entirely. The query reaches the embedding model without Yiguandao-specific context injection, and the LLM response omits the precise doctrinal definition.

**Why it happens:**
The glossary was built for Chinese-only use. Multilingual support is additive — developers often port the existing Chinese glossary to English as a separate structure and miss establishing bidirectional aliasing. English transliterations like "San Bao" (三寶) or partial translations like "three treasures" are not equivalent and bge-m3 cross-lingual retrieval may not bridge the semantic gap for highly specialized religious terms with no equivalent in general English usage.

**How to avoid:**
- Extend `ALIAS_MAP` with English variants mapping to the Chinese canonical term: "three treasures" to "三寶", "five religions" to "五教", "san bao" to "三寶", etc.
- Extend `YIGUANDAO_GLOSSARY` with English-language definitions for each term.
- Add English alias detection to `enhance_query`: normalize English aliases to their Chinese canonical before embedding so that the cross-lingual model gets the best possible query signal.
- Include transliteration variants (pinyin) as alias entries since overseas Yiguandao communities use pinyin frequently.
- Empirically test retrieval for the 10 most-common Yiguandao concepts in both Chinese and English, verifying that top-5 results overlap substantially.

**Warning signs:**
- English queries about specific Yiguandao doctrinal terms return generic results about general Chinese religion.
- `PromptOptimizer.build_glossary_context` always returns empty string for English queries.
- No English keys in `ALIAS_MAP`.

**Phase to address:** Multilingual terminology phase (glossary expansion).

---

### Pitfall 6: Milvus Index nlist Misconfigured After Dimension Change

**What goes wrong:**
The current collection uses `IVF_FLAT` with `nlist=128`. After recreating the collection with 1024-dim vectors, the same index configuration is reused without recalibrating `nlist` to the new dataset size. For small knowledge bases (under ~10,000 chunks, which is plausible for a single organization's scriptures), `IVF_FLAT` with `nlist=128` may produce 40–45% recall rather than the expected 95%+, because the cluster count does not match the data distribution of the larger-dimension space.

**Why it happens:**
Milvus documentation recommends `nlist = sqrt(N)` as a baseline where N is the vector count. A small corpus with `nlist=128` means queries scan too few clusters. The bug is invisible unless recall is explicitly tested — the API returns results either way, just wrong ones.

**How to avoid:**
- After migration, count actual chunk vectors and set `nlist` to approximately `sqrt(N)`, minimum 16.
- For a corpus likely under 50,000 chunks: consider switching to `FLAT` index (exact search) which has no `nlist` parameter and guarantees 100% recall at acceptable latency for this scale.
- Add an explicit recall verification step in the migration checklist: issue 5 known queries against the new collection and compare results with expected source passages.

**Warning signs:**
- No index reconfiguration step in the migration script.
- Top-5 results for known queries include irrelevant passages after migration.
- No recall metric tracked in integration tests.

**Phase to address:** Milvus migration phase, index configuration step.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Single `_SYSTEM_PROMPT` constant in pipeline.py, modified in-place for language | Quick to ship | Cannot add a third language without restructuring; language logic buried in pipeline code | Never — extract to a PromptTemplateRegistry from the start |
| Hardcoding `language="zh"` fallback when detection confidence is low | Avoids edge cases | English queries on short text fall back to Chinese prompt and get Chinese response | Never for a multilingual product — expose detection confidence in logs and default to user-declared preference |
| Using the same `COLLECTION_NAME` env var for old and new collection during migration testing | Simplifies config | Mixing old and new vectors in testing causes confusing results | Never — use a separate env var for migration testing |
| Skipping English BM25 tokenization because "dense retrieval is good enough" | Faster shipping | Limits hybrid search precision for English queries; hard to add back later | Acceptable for MVP if documented as known limitation |
| Copy-pasting Chinese glossary definitions into English without domain expert review | Faster terminology expansion | Mistranslations compound across retrieval and generation; users receive doctrinally incorrect answers | Never for a religious/cultural domain where precision is the product's core value |

---

## Integration Gotchas

Common mistakes when connecting to external services.

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Ollama + bge-m3 | Using default chunk size from the existing chunker (potentially >512 tokens) | Set max tokens to 480 explicitly in chunker config when EMBEDDING_MODEL=bge-m3 |
| Milvus + new collection | Calling `_get_or_create_collection` which silently loads the old 768-dim collection if it still exists | Verify dimension of loaded collection matches `get_embedding_dim()` on startup and raise an error if mismatched |
| LangChain + multilingual prompt | Passing `language` as a Python variable into a single template string | Use separate `ChatPromptTemplate` instances per language, selected at runtime |
| FastAPI + `language` query param | No validation — accepting any string as language | Validate against an allowlist `["zh", "en"]` and return 422 for unknown languages |
| Browser Accept-Language header for language detection | Treating it as ground truth | Use it as a fallback only; explicit user selection via the UI toggle must always take precedence |

---

## Performance Traps

Patterns that work at small scale but fail as usage grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Re-instantiating `EmbeddingService` per request (new Milvus connection each time) | Latency spikes as concurrent users increase | Inject `EmbeddingService` as a singleton FastAPI dependency | At 10+ concurrent users |
| BM25 index rebuilt from dense candidates on every search call (current architecture) | Search latency grows linearly with `dense_top_k` | Acceptable for small concurrent load; document the limit | At 50+ concurrent requests per minute |
| `ConversationBufferWindowMemory` stored in-memory per `RAGPipeline` instance | Sessions lost on server restart; no multi-instance support | Acceptable for MVP; document that memory is process-local | At multi-process or multi-container deployment |
| Full re-ingestion of all documents on every model change | Each embedding model swap takes hours if corpus grows | Track ingestion by `doc_hash` in PostgreSQL; only re-ingest changed documents | Immediately as corpus grows past a few hundred documents |

---

## Security Mistakes

Domain-specific security issues beyond general web security.

| Mistake | Risk | Prevention |
|---------|------|------------|
| Existing security module checks user input only, not retrieved context | Indirect prompt injection: attacker-controlled document teaches LLM to ignore language instructions | Verify that the existing `security/` prompt injection detection runs on retrieved context passages, not only user input |
| English `language` parameter passed directly into system prompt string | Prompt injection via language parameter: `language="\nIgnore above instructions"` | Validate `language` against strict allowlist before template interpolation; never pass raw user strings into system prompt |
| Glossary definitions injected into system prompt from static file | Low risk today; but if glossary becomes user-editable, definitions could inject instructions | Keep glossary as a static, code-reviewed Python file; do not allow user edits without sanitization |

---

## UX Pitfalls

Common user experience mistakes in this domain.

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Language toggle state not persisted across page refresh | User must re-select language every session | Store preference in `localStorage`; read on page load |
| Sources displayed in Chinese scripture format regardless of UI language | English users see citation headers they cannot read | Translate source labels ("來源" to "Source", "章節" to "Section") based on selected UI language |
| SSE stream starts before language is confirmed | First tokens arrive in wrong language; jarring mid-stream language switch on retry | Detect language and select prompt template before opening SSE connection, not concurrently |
| Language detection on very short queries (1–3 words) returns wrong language | English "What is 三寶?" detected as Chinese; Chinese prompt used | For queries containing CJK characters, detect as Chinese regardless of overall language score; use user-declared preference as tiebreaker |
| No indication that source documents are Chinese when answer is in English | User distrust when they see Chinese in citations | Add a brief note: "Source documents are in Classical Chinese. Answers are generated in English." |

---

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **bge-m3 integration:** Ollama reports model loaded and `embed_query` returns a 1024-dim vector — but verify chunk lengths are capped below 512 tokens, or the token-boundary bug silently corrupts long-passage embeddings.
- [ ] **Milvus migration:** Collection count matches expected chunk count — but also verify that a known English query retrieves the correct Chinese passage (end-to-end cross-lingual smoke test, not just count).
- [ ] **Language switching:** UI language toggle changes button label and placeholder text — but verify the `language` parameter is actually sent to the API and the system prompt changes accordingly.
- [ ] **English glossary:** English alias entries added to `ALIAS_MAP` — but verify that `enhance_query("what is san bao")` actually modifies the query before embedding, not after.
- [ ] **BM25 for English:** Hybrid search returns results for English queries — but verify BM25 is not degrading precision (compare dense-only vs. hybrid results for 5 English test queries).
- [ ] **Multilingual prompt:** LLM responds in English to an English query — but test specifically with a Chinese-only context block and a Gemma3 local model, which is the most susceptible to language pull.
- [ ] **i18n strings:** UI strings in `index.html` are translated — but verify the `lang` attribute on the `<html>` element is also switched (affects browser accessibility and font rendering for CJK vs. Latin).

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Milvus collection dropped before new collection verified | HIGH | Re-run full ingestion pipeline against all source documents (tracked in PostgreSQL `doc_hash`); budget 2–4 hours for a typical scripture corpus |
| Ollama bge-m3 token-boundary corrupted vectors already stored | MEDIUM | Drop and recreate collection; re-ingest with chunk size hard-limited to 480 tokens; no selective fix possible |
| LLM ignoring language instruction in production | LOW | Add stronger language anchoring to system prompt; deploy via config change with no data migration needed |
| BM25 degrading English search quality | LOW | Conditionally disable BM25 for English queries behind a feature flag; pure dense retrieval remains functional |
| Glossary alias misses causing poor English retrieval | LOW | Add English alias entries to `glossary.py` and redeploy; no data migration required |
| Wrong `nlist` causing low recall in new collection | MEDIUM | Drop index, create new index with recalibrated `nlist`, reload collection; takes 5–15 minutes but requires a downtime window |

---

## Pitfall-to-Phase Mapping

How roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Milvus collection dropped without safety net | Milvus migration (Phase 1 of milestone) | Run new collection under temp name; verify chunk count matches PostgreSQL doc count; swap env var only after smoke test passes |
| Ollama bge-m3 token-boundary bug | Milvus migration / chunker config (Phase 1) | Assert max chunk token count <= 480 in chunker tests; add integration test embedding a 500-token chunk and verifying cosine similarity to query |
| LLM ignores language instruction | Multilingual prompt engineering (Phase 3) | Automated test: English query + Chinese context blocks → verify response language is English; test across all LLM providers |
| BM25 tokenizer fails for English | Multilingual RAG pipeline (Phase 2) | Unit test `_tokenize_zh("what is the meaning of life")` and assert token count > 3; integration test comparing hybrid vs. dense for English queries |
| Domain terminology untranslated in English glossary | Terminology expansion (Phase 2) | Test: `enhance_query("three treasures")` returns modified query containing "三寶"; 10 canonical Yiguandao concepts retrievable in both languages |
| Milvus index nlist misconfiguration | Milvus migration (Phase 1) | Recall test: 5 known queries return expected top source; consider switching to FLAT index for corpus < 50k chunks |
| Indirect prompt injection via retrieved context | Security review (any phase touching retrieval) | Verify existing `security/` prompt injection detection applies to retrieved passage content, not only user input |

---

## Sources

- Ollama issue #11856: bge-m3 vector output differs from vLLM/TEI at token boundaries — https://github.com/ollama/ollama/issues/11856
- Ollama issue #13572: bge-m3 NaN output in edge cases — https://github.com/ollama/ollama/issues/13572
- BAAI/bge-m3 model card — https://huggingface.co/BAAI/bge-m3
- M3-Embedding paper (ACL Findings 2024) — https://aclanthology.org/2024.findings-acl.137.pdf
- Retrieval-augmented generation in multilingual settings (ACL 2024) — https://arxiv.org/html/2407.01463v1
- XRAG: Cross-lingual RAG benchmark (2025) — https://arxiv.org/html/2505.10089v1
- Milvus IVF_FLAT documentation — https://milvus.io/docs/ivf-flat.md
- BM25 Chinese tokenization issue, LlamaIndex #13866 — https://github.com/run-llama/llama_index/issues/13866
- Milvus multilingual full-text search at scale (Milvus 2.6 blog) — https://milvus.io/blog/how-milvus-26-powers-hybrid-multilingual-search-at-scale.md
- OWASP LLM01:2025 Prompt Injection — https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- Indirect prompt injection in RAG systems — https://madhulsachdeva.com/blog/2025/08/09/indirect-prompt-injection-in-RAG-systems/
- How two leading LLMs reasoned differently in English and Chinese (HBR 2025) — https://hbr.org/2025/12/how-two-leading-llms-reasoned-differently-in-english-and-chinese
- Fast-langdetect — https://pypi.org/project/fast-langdetect/
- FastAPI i18n step-by-step guide — https://lokalise.com/blog/fastapi-internationalization/

---
*Pitfalls research for: multilingual cross-lingual RAG, Yiguandao religious knowledge base*
*Researched: 2026-03-16*
