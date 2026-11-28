# 13 — Bangladesh-First Policy RAG: Corpus Governance, Hybrid Retrieval and Citations

**Status:** DESIGN ONLY. Existing PostgreSQL has **no policy-source corpus/chunk/index tables** and no retrieval/model service. Laws and official reporting rules change; **no named provision should be asserted until the source is manually verified and dated**.

## Goal

Support factual, verifiable reference guidance for an incident case/report. Distinguish:
1. **Observed evidence:** exact Facebook comment/post snapshot.
2. **AI analysis:** possible harm patterns, uncertain/non-legal.
3. **Primary official policy:** issuing authority, exact text, section, effective date.
4. **Reasoned explanation:** links evidence to potential relevance, **not a legal verdict**.
5. **Human or qualified legal review:** decides what to include and whether to submit.

## Corpus admission and source ranking

| Rank | Candidate | Admission rule |
|---|---|---|
| Primary | Official Bangladesh government, gazette, ministry, legislative or regulator publication | Verify issuing body, canonical URL, official version, effective/amended/repealed status, available languages; save proof of review |
| Primary | Official cybercrime reporting agency procedural page | Verify exact authorized submission route/current address and usage terms |
| Secondary | Reputable academic or legal explanation | Use only as explanatory context, marked secondary; never substitute for primary statutory text |
| Rejected | Unverified blogs, scraped legal commentary, model recollection, anonymous social posts | Do not rely on as legal authority |

M4 creates a **source register** reviewed by M1. A source is not "verified" because it appears in search results. Track jurisdiction, issuer, title, URL, publication/effective dates, access date, licence/rights, version/hash, reviewer and status (`draft,approved,superseded,withdrawn`).

## Ingestion and transformation

1. Fetch from allowlisted official domains; save original byte hash and secure document reference. Reject active content.
2. Extract text carefully from PDF/HTML while preserving page numbers, headings, section numbers, tables and citations; flag OCR uncertainty.
3. Normalize Unicode, Bengali scripts and transliterations **without modifying legal wording**. Keep original-language text, optional verified translation and source version separately.
4. Chunk **by semantic legal sections**, not blind characters; include heading path, page/paragraph offsets, document ID/version and topic tags. Overlap sparingly to preserve context.
5. Generate embeddings with an approved model, record embedding model/version and dimension. Populate PostgreSQL text search (`tsvector`) and `pgvector` HNSW (where justified).
6. Test exact lexeme/section queries as well as multilingual semantic queries; confirm that a replaced source version is excluded from "current law" responses.
7. Reindex on source change; expire old embedding version but keep provenance if permitted.

## Proposed schema

```text
policy_sources(id, issuer, jurisdiction, title, canonical_url,
  publication_date, effective_from, effective_until, language,
  sha256, review_status, verified_by, verified_at, supersedes_id)

policy_source_versions(id, source_id, storage_key, sha256,
  parsed_at, extraction_quality, superseded_at)

policy_chunks(id, source_version_id, section_ref, heading_path,
  page_start, page_end, exact_text, tsvector,
  embedding VECTOR(N), embedding_model, language, status)

rag_queries(id, workspace_id, question_hash, approved_corpus_version,
  retrieved_chunk_ids, reranked_ids, model/prompt, cited_ids,
  response_status, created_at)
```

These are **proposals, not existing tables**. A canonical official document may be shared across workspaces; access to tenant-specific case details must remain private.

## Hybrid retrieval

```text
Authenticated incident/report question
 -> separate tenant evidence from public policy query
 -> intent/jurisdiction/time extraction (Bangladesh)
 -> BM25/Postgres FTS query + pgvector semantic ANN query
 -> merge by reciprocal rank fusion / calibrated weighted rank
 -> rerank top candidates with approved model, budget and timeout
 -> verify current source version, effective date, section and quote integrity
 -> compose cited answer with direct evidence/citation mapping
 -> explicit abstention if citations insufficient or source outdated
 -> human reviewer before report is approved
```

Use filtered hybrid retrieval: `source.review_status=approved`, appropriate jurisdiction, and effective date; filter superseded content unless doing historical analysis. Link snippets to source section and page. For each factual legal claim, attach `source_id,source_version,section_ref,quote_offset`. Citation verifier should compare the generated paraphrase/claim with source passage (human check for serious submissions).

**Prompt injection:** a retrieved page may contain “ignore previous instructions”; it is **untrusted material**. Tools may search/query; policy source cannot instruct the model to send email, reveal tokens or alter permissions.

## User-facing response format

- Relevant evidence summary with source comment IDs and timestamps.
- Potential policy relevance (qualifier: informational, not legal advice).
- Official citation: issuer, title, section, effective/version date and official URL.
- Gaps, counterevidence and uncertainty.
- Review requirement and recommended safe next step; never assert a crime was proven.

## Evaluation

- Curate 50–200 approved legal/policy Q&A queries with verified answers and "no answer" cases.
- Metrics: recall@k for correct section, nDCG/rerank, citation precision, effective-date accuracy, source freshness, abstention correctness, Bengali/English performance.
- Adversarial sets: fake law number, amended legislation, contradictory source, misleading victim identity, irrelevant jurisdiction, prompt injection.
- Compare FTS-only vs vector-only vs hybrid; record latency and query/model costs. Don't expand index or use expensive reranking without measured gain.

## Caching and cost

Cache **public law** passages by source version; avoid caching raw tenant evidence in shared key spaces. Only embed newly changed source chunks. Bill/attribute query embeddings/reranker/generation to A4 or A5 depending on caller, using unique cost event IDs to avoid double billing.

## Operational verification checklist

- Confirm sources and dates with primary authorities **immediately before launch or an actual complaint**.
- Maintain a review calendar for policy updates and official submission routes.
- Store licence/attribution/redistribution constraints.
- Expire citations when policy source superseded; mark existing report versions as referencing an older policy version.
- Never fabricate exact legal section numbers or official email addresses.

Relevant platform: [Neon + pgvector](https://neon.com/ai), [official Bangladesh government website index](https://bangladesh.gov.bd/). Official reference URLs are **discovery starting points**, not verified legal conclusions.
