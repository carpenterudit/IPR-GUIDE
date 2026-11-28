# IPR Guide — M5 Test Report

**Backend Test Command:** `.\.venv\Scripts\python.exe -m pytest -v -rs` (inside `F:\Udit Minor 1\IPR-Guide\backend`)  
**Alembic Verification:** `.\.venv\Scripts\python.exe -m alembic history` & `alembic upgrade head --sql`  
**Frontend Build / Typecheck Command:** `npm.cmd run build` (`tsc -b && vite build` inside `F:\Udit Minor 1\IPR-Guide\frontend`)  
**Execution Date:** 2026-11-25

---

## 1. Exact Summary Counts

### Backend (`pytest -v -rs`, Duration: `89.46s`)
| Category | Count | Details |
|---|---|---|
| **Total Collected** | **65** | Full M1 + M2 + M3 + M4 + M5 backend suite |
| **Passed** | **58** | All M1–M4 tests plus 9 new M5 unit/mocked/API tests |
| **Failed** | **0** | Initial 2 failures (`clean_abstract_text` trailing space before punctuation & OpenAlex invalid-URL fallback) fixed cleanly and re-verified |
| **Skipped / Blocked / Not Executed** | **7** | Live PostgreSQL 16 (6 tests) and live Redis 7 (1 test) unavailable on host (`5432`/`6379` closed); SQLite was **not** substituted |

### External Provider Testing Scope (Honesty Notice)
- **Mocked HTTP + Local Demo Corpus:** OpenAlex, Crossref, and arXiv adapters were verified using **`httpx.MockTransport` mocked HTTP responses**, and `DemoPatentCorpusProvider` was tested against the local `app/data/demo_patents.json` dataset. Live internet API calls to OpenAlex/Crossref/arXiv were not required or asserted in automated unit tests, and `PatentsViewSearchProvider` was verified in its disabled/skipped state (`ENABLE_PATENTSVIEW=false`).

### Alembic Migration Verification
- `alembic history` confirmed linear chain `<base> -> 0001_initial_schema -> 0002_m3_inventions_documents -> 0003_m4_feature_extraction -> 0004_m5_prior_art_discovery (head)`.
- `alembic upgrade head --sql` generated valid `PostgresqlImpl` DDL for all 18 tables + M3/M4/M5 columns, FKs, and indexes. Live execution (`alembic upgrade head`) remains **BLOCKED** until PostgreSQL 16 is running.

### Frontend (`tsc -b && vite build`, Duration: `18.60s`)
- **Status:** **PASSED (`0` TypeScript or Vite bundling errors)** — `1700` modules transformed (`dist/index.html`, CSS, and JS bundles generated).

---

## 2. Newly Added M5 Tests Passing (9)

- **`tests/test_search_providers.py` (7 passed):**
  - `test_query_generation_phrases_combos_synonyms_and_concepts` — Verifies exact phrase quotes, keyword combos, synonym expansions (`sensor`, `electrode`, `lpwan`, `agricultural`), and concept queries
  - `test_normalization_helpers_handle_missing_and_invalid_inputs` — Verifies URL validation (`javascript:`/`not-a-url` rejected), DOI normalization, JATS XML tag stripping, and OpenAlex inverted-index reconstruction
  - `test_openalex_provider_mocked_http_and_missing_metadata` — Mocked OpenAlex HTTP JSON parsing, missing abstracts/authors, and valid fallback URL selection when `landing_page_url` is invalid (`ftp://`)
  - `test_crossref_and_arxiv_providers_mocked_http` — Mocked Crossref JSON and arXiv Atom XML feed parsing
  - `test_demo_corpus_and_optional_patentsview_skipped` — Curated demo patent matching (`is_demo_data=True`) and `PatentsViewSearchProvider` clean `skipped` behavior
  - `test_timeout_rate_limit_and_provider_error_isolation` — OpenAlex `ReadTimeout`, Crossref HTTP `429` retry + `rate_limited`, while `demo_patent_corpus` succeeds cleanly
  - `test_deduplication_and_explainable_relevance_ranking` — DOI duplicate metadata enrichment, title deduplication, matched feature codes, and non-legal algorithmic explanation
- **`tests/test_discovery_api.py` (2 passed):**
  - `test_discovery_endpoints_require_auth_and_enforce_ownership` — `401` unauthenticated and `403` non-owner
  - `test_discovery_partial_failure_ranking_and_source_retrieval` — `completed_with_warnings` status, ranked results, `"Not a Legal Novelty"` score label, legal disclaimer, `/sources`, `/search-runs`, `/search-runs/{id}`, `/sources/{id}` owner/admin access vs `403` non-owner

*(All 49 M1–M4 unit/API tests also continued to pass, with `test_models.py` updated to assert all 18 registered tables.)*

---

## 3. Blocked / Not Executed Live Integration Tests (7)

1. `tests/test_database_migrations.py::test_postgres_connectivity_and_schema_if_available` — **BLOCKED** (PostgreSQL unreachable on `127.0.0.1:5432`)
2. `tests/test_postgres_redis_integration.py::test_postgres_auth_persistence_rotation_and_reuse_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
3. `tests/test_postgres_redis_integration.py::test_postgres_sliding_window_fallback_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
4. `tests/test_postgres_redis_integration.py::test_redis_sliding_window_live_integration` — **BLOCKED** (Live Redis 7 unavailable)
5. `tests/test_postgres_redis_integration.py::test_postgres_m3_invention_and_document_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
6. `tests/test_postgres_redis_integration.py::test_postgres_m4_analysis_and_features_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)
7. `tests/test_postgres_redis_integration.py::test_postgres_m5_discovery_persistence_integration` — **BLOCKED** (Live PostgreSQL 16 unavailable)

---

## 4. Commands to Execute Pending Integration Tests

```powershell
cd "F:\Udit Minor 1\IPR-Guide"
docker compose up -d

cd "F:\Udit Minor 1\IPR-Guide\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v tests/test_database_migrations.py tests/test_postgres_redis_integration.py -rs
```
