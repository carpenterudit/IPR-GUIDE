# IPR Guide — Frontend Automated Testing Guide (`M9.5`)

This guide documents the frontend testing stack, configuration, repeatable commands, mocking strategy, coverage results, and known scope limitations for **IPR Guide**.

---

## 1. Testing Stack & Installed Versions

Installed cleanly in `frontend/package.json` (`devDependencies`) compatible with React `18.3.1`, TypeScript `5.7.2`, and Vite `6.0.7`:

| Package | Version | Role |
|---|---|---|
| `vitest` | `^2.1.8` | Fast Vite-native test runner with `jsdom` environment |
| `@vitest/coverage-v8` | `^2.1.8` | V8 statement/branch/function/line coverage reporting |
| `@testing-library/react` | `^16.1.0` | DOM rendering & semantic accessibility queries (`getByRole`, `getByLabelText`) |
| `@testing-library/user-event` | `^14.5.2` | Realistic user keyboard, click, select, and file upload simulation |
| `@testing-library/jest-dom` | `^6.6.3` | Custom DOM assertions (`toBeInTheDocument`, `toBeDisabled`, `toHaveTextContent`) |
| `jsdom` | `^25.0.1` | Browser-like DOM implementation under Node.js |

---

## 2. Installation & Execution Commands

Run from `F:\Udit Minor 1\IPR-Guide\frontend`:

```powershell
# Install dependencies (including devDependencies)
npm.cmd install

# Run full frontend test suite once
npm.cmd run test

# Run tests in watch mode during development
npm.cmd run test:watch

# Run tests and generate V8 coverage report (text, HTML & coverage/coverage-summary.json)
npm.cmd run test:coverage

# Run TypeScript type check + Vite production bundle
npm.cmd run build
```

> **Windows Compatibility Note (`vitest.config.ts`):** `pool: "forks"` with `poolOptions.forks.singleFork: true` is configured so Vitest shares Vite's transformed `lucide-react` / `jsdom` module graph safely on Windows without worker-thread deadlocks.

---

## 3. Test Folder Structure

```text
frontend/
├── vitest.config.ts                          # Vitest + jsdom + V8 coverage config
└── src/test/
    ├── setup.ts                              # jest-dom matchers, URL.createObjectURL stub, afterEach cleanup & token/timer reset
    ├── test-utils.tsx                        # renderWithProviders (MemoryRouter + fresh QueryClient + real AuthProvider)
    ├── mocks/fixtures.ts                     # Strictly typed deterministic fixtures + makeAxiosError() helper
    ├── api_client_and_hooks.test.tsx         # Token memory helpers, 429 Retry-After parsing, useRateLimitCooldown countdown
    ├── auth.test.tsx                         # AuthContext, Login, Register, Forgot Password, Reset Password & 429 UX
    ├── pipeline.test.tsx                     # M9.1 UnifiedPipelineSection polling/retry/error recovery & AnalysesPage (/analyses)
    ├── profile.test.tsx                      # ProfilePage view/edit, read-only fields, Change Password & session revocation
    ├── inventions.test.tsx                   # InventionDashboardPage, Create/Edit/Detail pages, DocumentUploadSection validation
    ├── analysis_discovery_comparison.test.tsx# AnalysisSection (AI + deterministic fallback), DiscoverySection, ComparisonSection
    ├── search_and_reports.test.tsx           # Standalone PatentSearchPage (M9.2.1), ReportSection (M7), MyReportsPage & ReportPreviewModal (M9.2.2)
    ├── admin_governance_logs.test.tsx        # App AdminRoute guards, Navbar hiding, AdminDashboardPage, AdminDataSourcesPage, AdminSystemLogsPage (M9.4)
    └── learn_and_support.test.tsx            # LearnIprPage, LearnTopicDetailPage, SupportCenterPage
```

---

## 4. Mocking Strategy & Isolation Rules

1. **Controlled API Module Spies (`vi.spyOn`):**
   - Existing API clients (`authApi`, `inventionApi`, `analysisApi`, `discoveryApi`, `comparisonApi`, `reportApi`, `adminApi`, `learningApi`, `supportApi`) are spied on directly in tests rather than running a live backend or hitting external APIs (`Gemini`, `OpenAlex`, `Crossref`, `arXiv`, `PatentsView`).
   - Realistic `AxiosError` responses with `Retry-After` headers and `ApiErrorEnvelope` bodies are synthesized via `makeAxiosError(...)`.
2. **Real Providers Under Test:**
   - Components render inside real `MemoryRouter`, fresh per-test `QueryClient` (`retry: false, gcTime: 0`), and real `AuthProvider`.
   - `afterEach` automatically cleans up React trees (`cleanup()`), clears in-memory JWT state (`setAccessToken(null)`), and restores real timers (`vi.useRealTimers()`).

---

## 5. Latest Measured Test & Coverage Results (2026-11-28, M9.6 Final Closure)

* **Frontend Test Suite (`npm.cmd run test`):** **9 test files passed (9), 37 tests passed, 0 failed, 0 skipped** (`40.14s`).
* **V8 Coverage (`npm.cmd run test:coverage`):**
  * **Statements (`All files`):** **82.05%** (Target `>= 60%`)
  * **Branches (`All files`):** **79.82%** (Target `>= 55%`)
  * **Lines (`All files`):** **82.05%**
  * **Functions (`All files`):** **57.39%**
  * Key module coverage: `App.tsx` (`100%`), `Navbar.tsx` (`100%`), `AuthContext.tsx` (`96.42%`), `useRateLimitCooldown.ts` (`95.45%`), `PipelineStageTimeline.tsx` (`96.94%`), `UnifiedPipelineSection.tsx` (`89.45%`), `AnalysesPage.tsx` (`87.69%`), `src/components/*` (`92.63%`), `src/pages/*` (`83.86%`).
  * API wrapper files (`src/api/*`) intentionally score low (`11.45%` overall) because individual endpoint functions are spied out to isolate tests from network calls, while `src/api/client.ts` helpers reach `52.13%` (`84.61%` branch coverage).
* **Production Build (`npm.cmd run build`):** Passed (`exit code 0`, `0` TypeScript/Vite errors, `1725` modules transformed).

---

## 6. Defects Discovered & Minimal Fixes Applied During M9.5

1. **Unhandled Promise Rejections on Invention Form Errors ([CreateInventionPage.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/pages/CreateInventionPage.tsx), [EditInventionPage.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/pages/EditInventionPage.tsx)):** Wrapped `mutateAsync(payload)` in `try/catch` because errors are surfaced through TanStack Query `onError` UI state and `InventionForm`'s `onSubmit` was previously left unhandled on rejection.
2. **Missing Form Label Associations ([SupportCenterPage.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/pages/SupportCenterPage.tsx)):** Linked `<label htmlFor="...">` attributes to `Subject`, `Category`, `Priority`, and `Description` controls so screen readers and semantic queries identify them cleanly.
3. **Missing Accessible Control Names & Status Roles ([AdminDashboardPage.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/pages/AdminDashboardPage.tsx), [ProfilePage.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/pages/ProfilePage.tsx), [ReportSection.tsx](file:///F:/Udit%20Minor%201/IPR-Guide/frontend/src/components/ReportSection.tsx)):** Added `aria-label` on admin user role/filter selects, `role="status"` on `profileSuccess`, and removed a duplicate `invalidateQueries(["my-reports"])` call.

---

## 7. Known Scope Limitations

* **No Real Browser E2E / Live API Calls:** Frontend component tests (including `M9.1` `UnifiedPipelineSection.tsx` & `AnalysesPage.tsx` in `pipeline.test.tsx`) execute in `jsdom` with controlled `vi.spyOn` API doubles; live browser rendering (`Playwright`) and live PostgreSQL/Redis/Gemini/OpenAlex end-to-end execution require live infrastructure (scheduled for **M10**).
