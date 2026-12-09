# Verification Report: adaptive-feed-pulse

Date: 2026-12-09

## Summary

| Dimension | Status |
|---|---|
| Completeness | 26/26 tasks; 11 requirements in 1 new capability |
| Correctness | 11/11 ADDED requirements mapped; scenario coverage via 10 new backend tests + real browser |
| Coherence | Design decisions followed (signal → pulse → ranking; no mastery inflation) |

## Evidence

- Backend: `pytest -q` → **31 passed** (10 new pulse tests: classification, batch API, invalid items, focus/exploration, lower/raise target, reason not on harder posts, cross-user isolation, mastery untouched, RLS static).
- Database: Alembic `0003_feed_pulse` upgrades successfully on SQLite; creates `feed_signals` / `user_pulses` indexes; PostgreSQL policy SQL present.
- Frontend: `npm run typecheck` and `npm run build` pass.
- Real browser:
  - real scroll generated **13** signals, a 20s deep dwell on a physics post, and the AI observation strip updated to `物理学 / 最近在「…」停了 20 秒`;
  - clicking a card increased pulse signal count **17 → 18** (tap captured before SPA navigation);
  - next feed after signals used pulse reasons and no longer wrote “先降难度” on harder posts.
- Mobile 390px iframe: 2-column masonry, pulse strip visible, key point on cards, no horizontal overflow.
- Mastery check: scroll/deep signals never call `learning.record_event`; tests assert `mastery == []` after signals.

## Issues

### CRITICAL
None.

### WARNING
1. **Real PostgreSQL RLS not executed** — no Docker/Postgres on this machine. `0003` policies exist and app-layer isolation is tested; run the README §8 checks in production.
2. **No explicit “not interested” control** — the system relies on quick skips, negative affinity and exploration. Add a long-press/negative feedback control after real-user validation.
3. **Pulse summary is rule-based** — intentional zero-cost/explainable choice; natural-language generation can be added later.

### SUGGESTION
1. Tune thresholds (20s deep, 1.5s quick-skip) with real telemetry.
2. Add a Playwright test for scroll/dwell sampling to replace manual browser checks.
3. Consider a small “为什么推这个” disclosure showing the exact pulse signals per card.

## Final Assessment

No critical issues found. 3 warnings to consider. Ready for archive with the noted improvements. The only unverified production behavior is real PostgreSQL RLS, blocked by missing infrastructure rather than missing implementation.
