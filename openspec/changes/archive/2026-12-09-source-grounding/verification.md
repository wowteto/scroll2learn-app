# Verification Report: source-grounding

Date: 2026-12-09

## Summary

| Dimension | Status |
|---|---|
| Completeness | All tracked tasks; 3 new capabilities |
| Correctness | 56 backend tests pass; live source audit and TinyFish search verified |
| Coherence | Link health, search provider, reports and UI labels follow design |

## Evidence

- **Source audit (live, dev DB)**: 39 sources → **36 reachable**, **1 blocked** (DOI 403 anti-bot), **0 unreachable/404**, **2 unverified** (user textbook sources without URL).
- Source fixes: 10 seed URLs replaced (MDN, Wikipedia, GPS.gov, Healthline, Nature Scitable, Learning Scientists); existing DB sources repaired.
- **Search live**: `SEARCH_PROVIDER=tinyfish` → `GET /admin/sources/search?q=进程 线程 区别` returned Chinese results from Tencent Cloud / Alibaba Cloud with provider `tinyfish`.
- **TinyFish MCP**: CLI 0.59.0 installed; MCP server added to `~/.config/opencode/opencode.jsonc`; real Search + Fetch verified (`docs.tinyfish.ai/using-with-ai`, 2.5s).
- **API/UI**: post detail returns source domain/status/http/verified_at/error; UI shows 可访问/站点拦截/打不开/未核验 and the fixed note `链接可访问 ≠ 事实正确`; `内容有误` dialog posts a private report; admin has verify/search/report panels.
- **Tests**: `pytest -q` → **56 passed** (empty source unverified, admin auth, provider none/unknown, URL filtering, report isolation, admin resolve, RLS static).
- **Build**: TypeScript strict + `next build` pass.

## Issues

### CRITICAL
None.

### WARNING
1. **Real PostgreSQL RLS not executed** — 0006 policy is static-tested; app-level isolation tested.
2. **Factual correctness is not automatic** — reachable links can still be wrong; no legal-grade fact checking.
3. **One source blocked** — DOI returns 403 to automated checks; browser access may still work. UI labels it as blocked, not broken.
4. **TinyFish key exposure** — the key was pasted in chat; user should rotate it and update `.env`.
5. **No automatic grounded publishing** — source filtering function exists; generated posts still require admin/human review.

### SUGGESTION
1. Add an admin UI to publish a grounded draft with source constraints.
2. Add cross-source agreement checks (two independent sources).
3. Add OCR for scanned PDFs.

## Final Assessment

No critical issues found. 5 warnings to consider. Ready for archive with noted improvements. Real RLS and factual verification remain production work, not silently claimed as completed.
