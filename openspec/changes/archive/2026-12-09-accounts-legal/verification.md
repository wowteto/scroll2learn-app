# Verification Report: accounts-legal

Date: 2026-12-09

## Summary

| Dimension | Status |
|---|---|
| Completeness | All tracked tasks; 2 new capabilities |
| Correctness | 63 backend tests pass; browser register/login/upgrade/delete/legal verified |
| Coherence | Guest gate, terms acceptance, legal pages, account deletion follow design |

## Evidence

- Backend `pytest -q` → **63 passed**:
  - register validation (email/password/legal), duplicate 409;
  - login success and generic 401 for wrong email/password;
  - password scrypt hash + verify, hash never returned;
  - anonymous upgrade keeps user_id and learning events;
  - duplicate upgrade email 409 keeps anonymous data;
  - account delete cascades and old token becomes 401;
  - migration 0007 static checks.
- Alembic `upgrade head` (0001→0007) succeeds on SQLite.
- Frontend `tsc --noEmit` + `next build` pass; routes include `/privacy`, `/terms`, `/refund`.
- Real browser:
  - no token → full AuthGate (登录/注册 + 先匿名体验);
  - register test account → Feed;
  - `/me` shows email account; logout → AuthGate;
  - login same account → `/me` with email;
  - anonymous → `/me` → 绑定邮箱 → email account, same progress;
  - guest `/privacy` displays full privacy notice (not blocked by auth gate).
  - Test accounts deleted via API afterwards (200).
- No API key printed in this verification.

## Capacity (not load-tested)

| Environment | Registered users | Concurrent | Bottleneck |
|---|---|---|---|
| Local SQLite + 1 uvicorn | 10–50 (test only) | 5–15 | single process + SQLite write lock |
| Postgres + 2–4 uvicorn | 500–2000 | 30–80 | DB connections + AI concurrency |
| Redis/queue/multi-instance | thousands–10000+ | 100+ | model cost/concurrency + search quota |

- CF Workers AI concurrency/neurons and TinyFish Search quota (30 req/min/person, 12k/day free) are the AI-side ceilings.
- Current local setup should NOT be sold as production capacity; deploy Postgres and run k6/locust before promising numbers.

## Issues

### CRITICAL
None.

### WARNING
1. **No email verification / password reset** — MVP only; add before public launch.
2. **Credentials on users table** — password hash is scrypt and never returned; production should split credentials and add key management.
3. **Real PostgreSQL RLS not executed** — no Docker/Postgres locally; app-layer isolation tested.
4. **No load test** — capacity table is an engineering estimate, not a guarantee.
5. **Legal pages are MVP templates** — not legal advice; need professional review before commercial launch.
6. **No payment** — refund page correctly states free/no auto-charge.

### SUGGESTION
1. Add email verification + password reset.
2. Add login rate limiting and lockout.
3. Add export data alongside delete account.
4. Run k6/locust on auth/feed without AI before launch.

## Final Assessment

No critical issues found. 6 warnings to consider. Ready for archive with noted improvements. Capacity and legal status are stated honestly, not as production guarantees.
