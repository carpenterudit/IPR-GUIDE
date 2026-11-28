# IPR Guide — M6 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `92.59s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **74** | Full M1 + M2 + M3 + M4 + M5 + M6 backend suite |
| **Passed** | **66** | All 58 M1–M5 unit/API tests plus 8 new M6 unit/mocked/API tests |
| **Failed** | **0** | Initial defects caught in M6 (`expected_embedding_dim` empty-string env parsing, `_assert_access(row.invention.user_id, ...)` in `get_comparison_detail`, and test tuple unpacking / warning hyphen match) fixed cleanly and re-verified |
| **Skipped / Blocked / Not Executed** | **8** | Live PostgreSQL 16 (7 tests: migration check + auth/rate-limit/M3/M4/M5/M6 persistence) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

### External AI & Embedding Provider Testing Scope (Honesty Notice)
- **Mocked HTTP Only (Zero Live External API Keys Required):** `GeminiEmbeddingProvider` and `run_gemini_source_comparison` were tested using **`httpx.MockTransport` mocked HTTP responses**, including mocked invalid-dimension vectors, timeouts, malformed JSON, and fabricated-evidence stripping. No live Gemini API calls were made (`GEMINI_API_KEY` is blank and `ENABLE_GEMINI_SEMANTIC_COMPARISON=false` by default).

### Alembic Migration Verification
- `alembic history` confirmed linear chain `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction -> 0004_m5_prior_art_discovery -> 0005_m6_comparison_gaps (head)`.
- `alembic upgrade head --sql` exited `0` (`ALEMBIC_SQL_OK`), generating valid `PostgresqlImpl` DDL extending `comparisons`, `documentation_gaps`, and `recommendations` cleanly. Live execution (`alembic upgrade head`) remains **BLOCKED** until PostgreSQL 16 is running.

### Frontend (`tsc -b && vite build`, Duration: `1m 12s`)
- **Status:** **PASSED (`exit code 0`, `0` TypeScript or Vite bundling errors)** — `1702` modules transformed (`dist/index.html`, `dist/assets/index-CtV7MQpc.css`, `dist/assets/index-DiUkSxSX.js`).

---

## 2. Newly Added M6 Tests Passing (8)

- **`tests/test_similarity_engine.py` (6 passed):**
  - `test_tfidf_cosine_ranking_and_empty_text_handling` — Verifies normalized TF-IDF cosine ordering, shared contributing terms, empty strings, and insufficient short text safety (`score=0.0`, `sufficient_input=False`)
  - `test_mocked_gemini_embedding_provider_and_dimension_validation` — Mocked `batchEmbedContents` cosine computation + dimension mismatch detection triggering deterministic fallback
  - `test_embedding_timeout_unavailable_and_malformed_fallback` — Timeout (`httpx.ReadTimeout`), missing API key fallback, and NaN vector rejection
  - `test_comparator_handles_duplicates_empty_abstracts_and_missing_features` — Source deduplication, low-confidence handling when abstract is missing, and missing-feature prose fallback
  - `test_gemini_comparison_strips_fabricated_evidence_and_handles_malformed_json` — Verifies fabricated Gemini quotes not present in source text are stripped (`stripped_ungrounded_count=1`), plus malformed JSON fallback warning
  - `test_gap_detection_and_recommendations_never_claim_non_novelty` — Verifies 7-point gap & recommendation generation, `deterministic` / `is_ai_generated=False` tagging, and non-legal novelty disclaimers
- **`tests/test_comparison_api.py` (2 passed):**
  - `test_m6_auth_ownership_and_compare_duplicate_flow` — `401` unauthenticated, `403` non-owner, `200` owner & admin across `/compare`, `/comparisons`, `/comparisons/{id}`, `/gaps`, `/recommendations`, duplicate comparison reuse (`duplicate_reused=True`), `force_rerun=True` history preservation, and verified evidence flags
  - `test_m6_empty_sources_still_runs_gap_detection_cleanly` — Graceful empty prior-art handling returning gaps, recommendations, and clear warning without errors

*(Also updated `tests/test_models.py` to assert all M6 foreign keys on `comparisons`, `documentation_gaps`, and `recommendations`; both model tests pass.)*

---

## 3. Blocked / Not Executed Live Integration Tests (8)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
7. `tests/test_postgres_redis_integration.py::test_postgres_m5_discovery_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
8. `tests/test_postgres_redis_integration.py::test_postgres_m6_comparison_and_gaps_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

---

## 4. Commands to Execute Pending Live Integration Tests

```powershell
cd "F:\Udit Minor 1\IPR-Guide"
docker compose up -d

cd "F:\Udit Minor 1\IPR-Guide\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```
